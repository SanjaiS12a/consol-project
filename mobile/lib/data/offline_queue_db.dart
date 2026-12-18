import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

part 'offline_queue_db.g.dart';

/// Queued offline shop-floor mutations (Order-First, +50/+100 taps, INR payments).
class OutboundEvents extends Table {
  IntColumn get id => integer().autoIncrement()();
  TextColumn get clientEventId => text().unique()();
  TextColumn get eventType => text()();
  TextColumn get payloadJson => text()();
  TextColumn get syncStatus => text().withDefault(const Constant('pending'))();
  TextColumn get lastError => text().nullable()();
  DateTimeColumn get createdAt => dateTime().withDefault(currentDateAndTime)();
}

/// Cached snapshot of active orders so the app stays usable offline.
class CachedOrders extends Table {
  IntColumn get id => integer()();
  TextColumn get orderCode => text()();
  TextColumn get customerName => text()();
  IntColumn get quantity => integer()();
  TextColumn get balanceInr => text()();
  TextColumn get rawJson => text()();
  DateTimeColumn get syncedAt => dateTime().withDefault(currentDateAndTime)();

  @override
  Set<Column> get primaryKey => {id};
}

@DriftDatabase(tables: [OutboundEvents, CachedOrders])
class OfflineQueueDatabase extends _$OfflineQueueDatabase {
  OfflineQueueDatabase() : super(_openConnection());

  @override
  int get schemaVersion => 1;

  Future<void> enqueueEvent({
    required String clientEventId,
    required String eventType,
    required Map<String, dynamic> payload,
  }) async {
    await into(outboundEvents).insertOnConflictUpdate(
      OutboundEventsCompanion.insert(
        clientEventId: clientEventId,
        eventType: eventType,
        payloadJson: jsonEncode(payload),
      ),
    );
  }

  Future<List<OutboundEvent>> pendingEvents() {
    return (select(outboundEvents)
          ..where((t) => t.syncStatus.equals('pending'))
          ..orderBy([(t) => OrderingTerm.asc(t.id)]))
        .get();
  }

  Future<void> markSynced(String clientEventId) async {
    await (update(outboundEvents)..where((t) => t.clientEventId.equals(clientEventId)))
        .write(const OutboundEventsCompanion(syncStatus: Value('synced')));
  }

  Future<void> markFailed(String clientEventId, String error) async {
    await (update(outboundEvents)..where((t) => t.clientEventId.equals(clientEventId)))
        .write(OutboundEventsCompanion(syncStatus: const Value('failed'), lastError: Value(error)));
  }

  Future<int> pendingCount() async {
    final rows = await pendingEvents();
    return rows.length;
  }
}

LazyDatabase _openConnection() {
  return LazyDatabase(() async {
    final dir = await getApplicationDocumentsDirectory();
    final file = File(p.join(dir.path, 'textileos_offline.sqlite'));
    return NativeDatabase.createInBackground(file);
  });
}
