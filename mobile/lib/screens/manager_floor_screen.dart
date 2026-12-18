import 'package:flutter/material.dart';
import '../services/sync_service.dart';

class ManagerFloorScreen extends StatefulWidget {
  const ManagerFloorScreen({
    super.key,
    required this.syncService,
    required this.orders,
    required this.onOrdersChanged,
  });

  final SyncService syncService;
  final List<Map<String, dynamic>> orders;
  final Future<void> Function() onOrdersChanged;

  @override
  State<ManagerFloorScreen> createState() => _ManagerFloorScreenState();
}

class _ManagerFloorScreenState extends State<ManagerFloorScreen> {
  int _pendingSyncCount = 0;

  @override
  void initState() {
    super.initState();
    _refreshPendingCount();
  }

  Future<void> _refreshPendingCount() async {
    final count = await widget.syncService.db.pendingCount();
    if (mounted) {
      setState(() => _pendingSyncCount = count);
    }
  }

  Future<void> _tapStage(int orderId, String stageName, {int deltaQty = 0, bool markDone = false}) async {
    final synced = await widget.syncService.queueStageTap(
      orderId: orderId,
      stageName: stageName,
      deltaQty: deltaQty,
      markDone: markDone,
    );
    await _refreshPendingCount();
    if (synced) {
      await widget.onOrdersChanged();
    } else if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Saved offline to SQLite queue; will sync automatically.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Container(
          width: double.infinity,
          margin: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: _pendingSyncCount > 0 ? const Color(0xFFFEF3C7) : const Color(0xFFCCFBF1),
            borderRadius: BorderRadius.circular(10),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Text(
                _pendingSyncCount > 0
                    ? 'Offline Queue: $_pendingSyncCount update(s) waiting to sync'
                    : 'All floor taps synced with PostgreSQL',
                style: const TextStyle(fontWeight: 600, color: Color(0xFF0F172A)),
              ),
              TextButton(
                onPressed: () async {
                  await widget.syncService.flushPending();
                  await _refreshPendingCount();
                  await widget.onOrdersChanged();
                },
                child: const Text('Sync Now'),
              ),
            ],
          ),
        ),
        Expanded(
          child: ListView.builder(
            padding: const EdgeInsets.all(16),
            itemCount: widget.orders.length,
            itemBuilder: (context, index) {
              final order = widget.orders[index];
              final stages = (order['stages'] as List<dynamic>? ?? []);
              return Card(
                color: Colors.white,
                margin: const EdgeInsets.only(bottom: 12),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(12),
                  side: const BorderSide(color: Color(0xFFE2E8F0)),
                ),
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text(
                            '${order['order_code']} · ${order['customer_name']}',
                            style: const TextStyle(fontWeight: 700, fontSize: 16),
                          ),
                          Text(
                            '₹${order['balance_inr']} due',
                            style: const TextStyle(
                              fontWeight: 700,
                              color: Color(0xFFE11D48),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(
                        '${order['quantity']} pcs · Due ${order['due_date']}',
                        style: const TextStyle(color: Color(0xFF475569)),
                      ),
                      const SizedBox(height: 10),
                      ...stages.map((raw) {
                        final stage = raw as Map<String, dynamic>;
                        final stageName = stage['stage_name'] as String;
                        final done = stage['status'] == 'done';
                        return Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                '${stageName.toUpperCase()} (${stage['completed_qty']}/${stage['target_qty']})',
                                style: const TextStyle(fontWeight: 600, fontSize: 13),
                              ),
                              if (!done)
                                Wrap(
                                  spacing: 6,
                                  children: [
                                    OutlinedButton(
                                      onPressed: () => _tapStage(order['id'] as int, stageName, deltaQty: 50),
                                      child: const Text('+50'),
                                    ),
                                    OutlinedButton(
                                      onPressed: () => _tapStage(order['id'] as int, stageName, deltaQty: 100),
                                      child: const Text('+100'),
                                    ),
                                    FilledButton(
                                      onPressed: () => _tapStage(order['id'] as int, stageName, markDone: true),
                                      child: const Text('Done'),
                                    ),
                                  ],
                                ),
                            ],
                          ),
                        );
                      }),
                    ],
                  ),
                ),
              );
            },
          ),
        ),
      ],
    );
  }
}
