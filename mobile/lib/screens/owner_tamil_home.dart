import 'package:flutter/material.dart';

class OwnerTamilHomeScreen extends StatelessWidget {
  const OwnerTamilHomeScreen({
    super.key,
    required this.activeOrderCount,
    required this.pendingBalanceInr,
    required this.rushOrderCount,
    required this.lastSyncedLabel,
  });

  final int activeOrderCount;
  final String pendingBalanceInr;
  final int rushOrderCount;
  final String lastSyncedLabel;

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            const Text(
              'தொழிற்சாலை நிலை (Tamil Home)',
              style: TextStyle(fontSize: 18, fontWeight: 700, color: Color(0xFF0F172A)),
            ),
            Text(
              lastSyncedLabel,
              style: const TextStyle(fontSize: 12, color: Color(0xFF64748B)),
            ),
          ],
        ),
        const SizedBox(height: 12),
        _KpiTile(label: 'செயலில் உள்ள ஆர்டர்கள் (Active Orders)', value: '$activeOrderCount'),
        _KpiTile(label: 'நிலுவைத் தொகை (Pending ₹)', value: '₹$pendingBalanceInr', accent: const Color(0xFFE11D48)),
        _KpiTile(label: 'அவசர ஆர்டர்கள் (Rush Orders)', value: '$rushOrderCount', accent: const Color(0xFFD97706)),
        const SizedBox(height: 16),
        Card(
          color: Colors.white,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: const BorderSide(color: Color(0xFFE2E8F0)),
          ),
          child: const Padding(
            padding: EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'தமிழ் குரல் & சாட் உதவியாளர் (Phase 3 MCP Ready)',
                  style: TextStyle(fontWeight: 700, fontSize: 15),
                ),
                SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    Chip(label: Text('இன்று எத்தனை ஆர்டர் முடிந்தது?')),
                    Chip(label: Text('யார் பணம் தர வேண்டும்?')),
                    Chip(label: Text('தாமதமான ஆர்டர்கள் எவை?')),
                  ],
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _KpiTile extends StatelessWidget {
  const _KpiTile({
    required this.label,
    required this.value,
    this.accent = const Color(0xFF0D9488),
  });

  final String label;
  final String value;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    return Card(
      color: Colors.white,
      margin: const EdgeInsets.only(bottom: 10),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: const BorderSide(color: Color(0xFFE2E8F0)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: [
            Flexible(child: Text(label, style: const TextStyle(fontWeight: 600))),
            Text(value, style: TextStyle(fontSize: 20, fontWeight: 700, color: accent)),
          ],
        ),
      ),
    );
  }
}
