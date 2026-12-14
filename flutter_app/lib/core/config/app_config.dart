class AppConfig {
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://volt-route.onrender.com/api',
  );

  static const String websiteUrl = String.fromEnvironment(
    'WEBSITE_URL',
    defaultValue: 'https://volt-route.vercel.app',
  );

  static const String googleWebClientId = String.fromEnvironment(
    'GOOGLE_WEB_CLIENT_ID',
    defaultValue: '',
  );

  static String get hostPortalUrl {
    final trimmed = websiteUrl.endsWith('/')
        ? websiteUrl.substring(0, websiteUrl.length - 1)
        : websiteUrl;
    return '$trimmed/host';
  }

  static const List<String> connectorTypes = <String>[
    'CCS2',
    'Type2',
    'Bharat AC-001',
    '15A socket',
  ];
}
