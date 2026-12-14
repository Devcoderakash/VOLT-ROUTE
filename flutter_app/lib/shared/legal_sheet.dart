import 'package:flutter/material.dart';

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
                    isTerms ? 'VoltRoute Driver Terms' : 'VoltRoute Privacy Policy',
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
                  ? '1. Driver Bookings: Public chargers reserve bays instantly. Host Mobile-Stations confirm within 2 minutes or expire automatically.\n\n'
                    '2. UPI Payments: Payments go directly to the station/host UPI ID via your chosen UPI app.\n\n'
                    '3. Safety: Never operate the phone while moving. Stop safely before scanning OBD dongles or booking a bay.\n\n'
                    '4. Account Removal: You may delete your account at any time in Profile; personal identity data is anonymized.'
                  : '1. Data We Collect: Name, email, optional phone number, avatar URL (from Google or email signup), saved EV specs, GPS coordinates for station recommendations, and booking history.\n\n'
                    '2. Bluetooth & Wi-Fi OBD: Battery state-of-charge is read locally on-device from your adapter only when you connect; no proprietary cloud credentials are requested.\n\n'
                    '3. Host Contact Privacy: Host phone numbers remain masked until your slot request is accepted.\n\n'
                    '4. Deletion: Use Delete Account in Profile to wipe PII and cancel active bookings.',
              style: VoltTheme.body(size: 13.5, color: VoltColors.inkSecondary, height: 1.55),
            ),
          ],
        ),
      ),
    ),
  );
}
