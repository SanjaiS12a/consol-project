import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

import 'data/offline_queue_db.dart';
import 'screens/manager_floor_screen.dart';
import 'screens/owner_tamil_home.dart';
import 'services/sync_service.dart';

void main() {
  runApp(const TextileOSApp());
}

class TextileOSApp extends StatelessWidget {
  const TextileOSApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'TextileOS',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        brightness: Brightness.light,
        scaffoldBackgroundColor: const Color(0xFFF8FAFC),
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF0D9488),
          brightness: Brightness.light,
        ),
        useMaterial3: true,
      ),
      home: const TextileHomeShell(),
    );
  }
}

class TextileHomeShell extends StatefulWidget {
  const TextileHomeShell({super.key});

  @override
  State<TextileHomeShell> createState() => _TextileHomeShellState();
}

class _TextileHomeShellState extends State<TextileHomeShell> {
  static const _apiBase = String.fromEnvironment(
    'TEXTILEOS_API_URL',
    defaultValue: 'http://10.0.2.2:8000',
  );

  late final OfflineQueueDatabase _db;
  late SyncService _syncService;
  String _token = '';
  int _tabIndex = 0;
  List<Map<String, dynamic>> _orders = [];

  @override
  void initState() {
    super.initState();
    _db = OfflineQueueDatabase();
    _syncService = SyncService(db: _db, baseUrl: _apiBase, authToken: _token);
  }

  Future<void> _fetchOrders() async {
    if (_token.isEmpty) return;
    final res = await http.get(
      Uri.parse('$_apiBase/api/v1/orders'),
      headers: {'Authorization': 'Bearer $_token'},
    );
    if (res.statusCode == 200) {
      final list = jsonDecode(res.body) as List<dynamic>;
      if (mounted) {
        setState(() => _orders = list.cast<Map<String, dynamic>>());
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final totalPending = _orders.fold<double>(
      0,
      (sum, o) => sum + (double.tryParse('${o['balance_inr']}') ?? 0),
    );
    final rushCount = _orders.where((o) => o['is_rush'] == true).length;

    return Scaffold(
      appBar: AppBar(
        backgroundColor: Colors.white,
        foregroundColor: const Color(0xFF0F172A),
        elevation: 0.5,
        title: const Text('TextileOS Mobile', style: TextStyle(fontWeight: 700)),
      ),
      body: _tabIndex == 0
          ? ManagerFloorScreen(
              syncService: _syncService,
              orders: _orders,
              onOrdersChanged: _fetchOrders,
            )
          : OwnerTamilHomeScreen(
              activeOrderCount: _orders.length,
              pendingBalanceInr: totalPending.toStringAsFixed(2),
              rushOrderCount: rushCount,
              lastSyncedLabel: 'Synced locally',
            ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tabIndex,
        onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.fact_check_outlined), label: 'Floor Taps'),
          NavigationDestination(icon: Icon(Icons.translate_outlined), label: 'Owner தமிழ்'),
        ],
      ),
    );
  }
}
