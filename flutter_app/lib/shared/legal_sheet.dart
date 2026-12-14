import 'package:flutter/material.dart';

import '../core/api/volt_api.dart';
import '../core/theme/volt_theme.dart';

void showLegalSheet(BuildContext context, {required bool isTerms}) {
  showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (ctx) => Padding(
      padding: const EdgeInsets.fromLTRB(20, 16, 20, 28),
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  isTerms ? Icons.description_outlined : Icons.privacy_tip_outlined,
                  color: VoltColors.emeraldBright,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    isTerms ? 'VoltRoute Driver Terms' : 'VoltRoute Privacy Policy (DPDP)',
                    style: VoltTheme.display(size: 20),
                  ),
                ),
                IconButton(
                  onPressed: () => Navigator.pop(ctx),
                  icon: const Icon(Icons.close),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              isTerms
                  ? '1. Eligibility (18+): You must be 18 years or older to create an account, book bays, or use EV payments.\n\n'
                    '2. Driver Bookings: Public chargers reserve bays instantly. Host Mobile-Stations confirm within 2 minutes or expire automatically.\n\n'
                    '3. UPI Intent Payments: Bills are computed server-side from delivered kWh and paid via upi:// deep links directly to the host UPI ID (payment status is not gateway-webhook verified in this release).\n\n'
                    '4. Safety: Never operate the phone while moving. Stop safely before scanning OBD dongles or booking a bay.\n\n'
                    '5. Account Removal: Delete your account any time in Profile; personal identity data is anonymized.'
                  : '1. Data We Collect: Name, verified email, optional phone number, avatar URL, saved EV specs, GPS/search coordinates, bookings, and kWh bills (Version 2026-12-v1).\n\n'
                    '2. Who Sees Your Data: Host phones stay masked publicly until acceptance; hosts see your full phone only after accepting a booking.\n\n'
                    '3. Third-Party Processors: Google Sign-In (auth), Groq AI (non-PII station rationale only), OpenStreetMap/Photon/Overpass (maps & geocoding), Vercel/Render/Supabase (hosting & encrypted storage).\n\n'
                    '4. Retention & Storage: JWT tokens live in encrypted flutter_secure_storage (zero ad/tracking cookies). Personal records delete immediately upon Delete Account while anonymized financial ledgers stay retained for accounting compliance.\n\n'
                    '5. Rights & Grievance: Manage consents, export JSON data, or contact Grievance Officer (<GRIEVANCE_OFFICER_NAME> / <EMAIL>) from Profile.',
              style: VoltTheme.body(size: 13.5, color: VoltColors.inkSecondary, height: 1.55),
            ),
          ],
        ),
      ),
    ),
  );
}

void showGrievanceSheet(BuildContext context, VoltApi api) {
  final nameCtrl = TextEditingController();
  final emailCtrl = TextEditingController();
  final subjCtrl = TextEditingController();
  final msgCtrl = TextEditingController();
  String category = 'privacy';
  bool submitting = false;
  Map<String, dynamic> info = {
    'officer_name': '<GRIEVANCE_OFFICER_NAME>',
    'officer_email': '<EMAIL>',
    'resolution_sla': '15 days (DPDP Act, 2023)',
  };

  showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    builder: (ctx) {
      bool fetched = false;
      return StatefulBuilder(
        builder: (ctx, setModalState) {
          if (!fetched) {
            fetched = true;
            api.fetchGrievanceInfo().then((res) {
              if (ctx.mounted) setModalState(() => info = res);
            }).catchError((_) {});
          }
          return Padding(
            padding: EdgeInsets.fromLTRB(
              20,
              16,
              20,
              MediaQuery.of(ctx).viewInsets.bottom + 24,
            ),
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.support_agent_rounded, color: VoltColors.emerald),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text('DPDP Grievance Officer', style: VoltTheme.display(size: 19)),
                      ),
                      IconButton(onPressed: () => Navigator.pop(ctx), icon: const Icon(Icons.close)),
                    ],
                  ),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: VoltColors.surfaceElevated,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: VoltColors.border),
                    ),
                    child: Text(
                      'Officer: ${info['officer_name']}\nEmail: ${info['officer_email']}\nResolution SLA: ${info['resolution_sla']}',
                      style: VoltTheme.body(size: 12.5, color: VoltColors.inkSecondary, height: 1.45),
                    ),
                  ),
                  const SizedBox(height: 12),
                  TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'Your Name')),
                  const SizedBox(height: 8),
                  TextField(controller: emailCtrl, keyboardType: TextInputType.emailAddress, decoration: const InputDecoration(labelText: 'Email Address')),
                  const SizedBox(height: 8),
                  DropdownButtonFormField<String>(
                    initialValue: category,
                    decoration: const InputDecoration(labelText: 'Category'),
                    items: const [
                      DropdownMenuItem(value: 'privacy', child: Text('Privacy / Data Protection')),
                      DropdownMenuItem(value: 'data_correction', child: Text('Data Correction')),
                      DropdownMenuItem(value: 'consent_withdrawal', child: Text('Consent Withdrawal')),
                      DropdownMenuItem(value: 'safety', child: Text('Safety')),
                      DropdownMenuItem(value: 'billing', child: Text('Billing')),
                    ],
                    onChanged: (v) => setModalState(() => category = v ?? 'privacy'),
                  ),
                  const SizedBox(height: 8),
                  TextField(controller: subjCtrl, decoration: const InputDecoration(labelText: 'Subject')),
                  const SizedBox(height: 8),
                  TextField(
                    controller: msgCtrl,
                    maxLines: 3,
                    decoration: const InputDecoration(labelText: 'Details (min 10 chars)'),
                  ),
                  const SizedBox(height: 14),
                  FilledButton(
                    onPressed: submitting
                        ? null
                        : () async {
                            setModalState(() => submitting = true);
                            try {
                              final res = await api.submitGrievance(
                                name: nameCtrl.text.trim(),
                                email: emailCtrl.text.trim(),
                                category: category,
                                subject: subjCtrl.text.trim(),
                                message: msgCtrl.text.trim(),
                              );
                              if (!ctx.mounted) return;
                              Navigator.pop(ctx);
                              ScaffoldMessenger.of(context).showSnackBar(
                                SnackBar(content: Text('Logged grievance ${res['grievance_id']}')),
                              );
                            } catch (e) {
                              setModalState(() => submitting = false);
                              if (ctx.mounted) {
                                ScaffoldMessenger.of(ctx).showSnackBar(SnackBar(content: Text(e.toString())));
                              }
                            }
                          },
                    child: Text(submitting ? 'Submitting...' : 'Submit Grievance'),
                  ),
                ],
              ),
            ),
          );
        },
      );
    },
  );
}
