import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/volt_theme.dart';
import 'booking_provider.dart';

Future<void> showRatingDialog(
  BuildContext context, {
  required String stationId,
  required String stationName,
  String? bookingId,
}) async {
  int stars = 5;
  final commentCtrl = TextEditingController();
  bool submitting = false;

  await showDialog<void>(
    context: context,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, setState) => AlertDialog(
        title: Text('Rate $stationName', style: VoltTheme.display(size: 18)),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: List.generate(5, (i) {
                final val = i + 1;
                return IconButton(
                  onPressed: () => setState(() => stars = val),
                  icon: Icon(
                    val <= stars ? Icons.star_rounded : Icons.star_border_rounded,
                    color: VoltColors.amber,
                    size: 32,
                  ),
                );
              }),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: commentCtrl,
              maxLines: 3,
              decoration: const InputDecoration(
                labelText: 'Optional feedback',
                hintText: 'Socket condition, speed, host support...',
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: submitting ? null : () => Navigator.pop(ctx),
            child: const Text('Skip'),
          ),
          FilledButton(
            onPressed: submitting
                ? null
                : () async {
                    setState(() => submitting = true);
                    try {
                      await context.read<BookingProvider>().rateStation(
                            stationId: stationId,
                            rating: stars,
                            comment: commentCtrl.text,
                            bookingId: bookingId,
                          );
                      if (ctx.mounted) Navigator.pop(ctx);
                      if (context.mounted) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('Thanks for rating this charger!')),
                        );
                      }
                    } catch (e) {
                      setState(() => submitting = false);
                      if (context.mounted) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          SnackBar(content: Text(e.toString())),
                        );
                      }
                    }
                  },
            child: Text(submitting ? 'Saving...' : 'Submit'),
          ),
        ],
      ),
    ),
  );
  commentCtrl.dispose();
}
