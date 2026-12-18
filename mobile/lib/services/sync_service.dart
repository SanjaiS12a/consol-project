import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:uuid/uuid.dart';

import '../data/offline_queue_db.dart';

class SyncSummary {
  final int applied;
  final int duplicates;
  final int failed;

  const SyncSummary({
    required this.applied,
    required this.duplicates,
    required this.failed,
  });
}

class SyncService {
  SyncService({
    required this.db,
    required this.baseUrl,
    required this.authToken,
  });

  final OfflineQueueDatabase db;
  final String baseUrl;
  final String authToken;
  static const _uuid = Uuid();

  /// Queue a +50 / +100 / Done stage tap locally and attempt immediate sync.
  Future<bool> queueStageTap({
    required int orderId,
    required String stageName,
    int deltaQty = 0,
    bool markDone = false,
  }) async {
    final eventId = _uuid.v4();
    await db.enqueueEvent(
      clientEventId: eventId,
      eventType: 'stage_tap',
      payload: {
        'order_id': orderId,
        'stage_name': stageName,
        'delta_qty': deltaQty,
        'mark_done': markDone,
      },
    );
    final summary = await flushPending();
    return summary.applied + summary.duplicates > 0;
  }

  /// Queue an Order-First 3-field order locally for idempotent upload.
  Future<void> queueQuickOrder({
    required int customerId,
    required int quantity,
    required String dueDate,
    String unitPriceInr = '0.00',
    String? advanceAmountInr,
  }) async {
    await db.enqueueEvent(
      clientEventId: _uuid.v4(),
      eventType: 'create_order',
      payload: {
        'customer_id': customerId,
        'quantity': quantity,
        'due_date': dueDate,
        'unit_price_inr': unitPriceInr,
        if (advanceAmountInr != null && advanceAmountInr.isNotEmpty)
          'advance_amount_inr': advanceAmountInr,
      },
    );
    await flushPending();
  }

  /// Push all pending SQLite events to POST /api/v1/sync/events idempotently.
  Future<SyncSummary> flushPending() async {
    final items = await db.pendingEvents();
    if (items.isEmpty) {
      return const SyncSummary(applied: 0, duplicates: 0, failed: 0);
    }

    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/v1/sync/events'),
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer $authToken',
        },
        body: jsonEncode({
          'events': items
              .map(
                (e) => {
                  'client_event_id': e.clientEventId,
                  'event_type': e.eventType,
                  'payload': jsonDecode(e.payloadJson),
                },
              )
              .toList(),
        }),
      );

      if (response.statusCode != 200) {
        return SyncSummary(applied: 0, duplicates: 0, failed: items.length);
      }

      final data = jsonDecode(response.body) as Map<String, dynamic>;
      final results = (data['results'] as List<dynamic>? ?? []);
      for (final r in results) {
        final row = r as Map<String, dynamic>;
        final id = row['client_event_id'] as String;
        final status = row['status'] as String;
        if (status == 'applied' || status == 'duplicate_ignored') {
          await db.markSynced(id);
        } else {
          await db.markFailed(id, (row['error'] ?? 'Sync failed').toString());
        }
      }

      return SyncSummary(
        applied: (data['applied'] as num?)?.toInt() ?? 0,
        duplicates: (data['duplicates'] as num?)?.toInt() ?? 0,
        failed: (data['failed'] as num?)?.toInt() ?? 0,
      );
    } catch (_) {
      // Offline: keep events in Drift SQLite queue for next connection window
      return SyncSummary(applied: 0, duplicates: 0, failed: items.length);
    }
  }
}
