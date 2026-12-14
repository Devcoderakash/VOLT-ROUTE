class UserProfile {
  final String id;
  final String? email;
  final String name;
  final String? pictureUrl;
  final String? phone;
  final bool phoneVerified;
  final String role;
  final bool isBlocked;
  final String language;
  final Map<String, bool> notificationPrefs;
  final int walletBalancePaise;
  final int sessionDuePaise;
  final int greenCredits;

  const UserProfile({
    required this.id,
    this.email,
    required this.name,
    this.pictureUrl,
    this.phone,
    this.phoneVerified = false,
    this.role = 'driver',
    this.isBlocked = false,
    this.language = 'en',
    this.notificationPrefs = const {
      'booking_updates': true,
      'rescue_alerts': true,
      'promos': false,
    },
    this.walletBalancePaise = 0,
    this.sessionDuePaise = 0,
    this.greenCredits = 0,
  });

  factory UserProfile.fromJson(Map<String, dynamic> j) => UserProfile(
        id: j['id'] as String,
        email: j['email'] as String?,
        name: j['name'] as String? ?? 'EV Driver',
        pictureUrl: j['picture_url'] as String?,
        phone: j['phone'] as String?,
        phoneVerified: j['phone_verified'] as bool? ?? false,
        role: j['role'] as String? ?? 'driver',
        isBlocked: j['is_blocked'] as bool? ?? false,
        language: j['language'] as String? ?? 'en',
        notificationPrefs: (j['notification_prefs'] as Map<String, dynamic>? ?? {})
            .map((k, v) => MapEntry(k, v == true)),
        walletBalancePaise: (j['wallet_balance_paise'] as num? ?? 0).toInt(),
        sessionDuePaise: (j['session_due_paise'] as num? ?? 0).toInt(),
        greenCredits: (j['green_credits'] as num? ?? 0).toInt(),
      );

  Map<String, dynamic> toJson() => {
        'id': id,
        'email': email,
        'name': name,
        'picture_url': pictureUrl,
        'phone': phone,
        'phone_verified': phoneVerified,
        'role': role,
        'is_blocked': isBlocked,
        'language': language,
        'notification_prefs': notificationPrefs,
        'wallet_balance_paise': walletBalancePaise,
        'session_due_paise': sessionDuePaise,
        'green_credits': greenCredits,
      };
}

class ProfileStats {
  final double totalKwhCharged;
  final double moneySpent;
  final double co2SavedKg;
  final String co2EstimateLabel;
  final int rescueBookingsUsed;
  final int completedSessions;
  final int totalBookings;
  final int greenCredits;
  final int walletBalancePaise;
  final int availableBalancePaise;
  final int sessionDuePaise;

  const ProfileStats({
    required this.totalKwhCharged,
    required this.moneySpent,
    required this.co2SavedKg,
    required this.co2EstimateLabel,
    required this.rescueBookingsUsed,
    required this.completedSessions,
    required this.totalBookings,
    this.greenCredits = 0,
    this.walletBalancePaise = 0,
    this.availableBalancePaise = 0,
    this.sessionDuePaise = 0,
  });

  factory ProfileStats.fromJson(Map<String, dynamic> j) => ProfileStats(
        totalKwhCharged: (j['total_kwh_charged'] as num? ?? 0).toDouble(),
        moneySpent: (j['money_spent'] as num? ?? 0).toDouble(),
        co2SavedKg: (j['co2_saved_kg'] as num? ?? 0).toDouble(),
        co2EstimateLabel: j['co2_estimate_label'] as String? ?? 'estimated',
        rescueBookingsUsed: (j['rescue_bookings_used'] as num? ?? 0).toInt(),
        completedSessions: (j['completed_sessions'] as num? ?? 0).toInt(),
        totalBookings: (j['total_bookings'] as num? ?? 0).toInt(),
        greenCredits: (j['green_credits'] as num? ?? 0).toInt(),
        walletBalancePaise: (j['wallet_balance_paise'] as num? ?? 0).toInt(),
        availableBalancePaise: (j['available_balance_paise'] as num? ?? 0).toInt(),
        sessionDuePaise: (j['session_due_paise'] as num? ?? 0).toInt(),
      );
}
