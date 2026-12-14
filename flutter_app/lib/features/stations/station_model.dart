class StationModel {
  final String stationId;
  final String name;
  final double lat;
  final double lng;
  final int totalSlots;
  final int availableSlots;
  final int fastChargerCount;
  final double chargingRate;
  final double chargerKw;
  final String connectorType;
  final bool compatible;
  final String pricing;
  final double pricePerKwh;
  final double estimatedCost;
  final double rating;
  final int ratingCount;
  final String image;
  final String? photoUrl;
  final String address;
  final String stationType; // public | host
  final String? hostCategory; // home | shop | restaurant | dhaba
  final String? hostName;
  final String? hostPhone;
  final String openFrom;
  final String openTo;
  final bool isOpenNow;
  final String hostStatus;
  final bool verified;
  final bool isSlowCharger;
  final bool lastResortRescue;
  final String? emergencyNote;
  final List<String> reasonTags;
  final String source; // voltroute | host | google_places | osm_live
  final bool canBook;
  final double distanceKm;
  final double travelTimeMin;
  final double waitTimeMin;
  final double chargingTimeMin;
  final bool reachable;
  final double score;

  const StationModel({
    required this.stationId,
    required this.name,
    required this.lat,
    required this.lng,
    required this.totalSlots,
    required this.availableSlots,
    required this.fastChargerCount,
    required this.chargingRate,
    required this.chargerKw,
    required this.connectorType,
    this.compatible = true,
    required this.pricing,
    required this.pricePerKwh,
    required this.estimatedCost,
    required this.rating,
    required this.ratingCount,
    required this.image,
    this.photoUrl,
    required this.address,
    required this.stationType,
    this.hostCategory,
    this.hostName,
    this.hostPhone,
    required this.openFrom,
    required this.openTo,
    required this.isOpenNow,
    required this.hostStatus,
    required this.verified,
    required this.isSlowCharger,
    required this.lastResortRescue,
    this.emergencyNote,
    required this.reasonTags,
    this.source = 'voltroute',
    this.canBook = true,
    required this.distanceKm,
    required this.travelTimeMin,
    required this.waitTimeMin,
    required this.chargingTimeMin,
    required this.reachable,
    required this.score,
  });

  bool get isHost => stationType == 'host';
  bool get isFastDc => fastChargerCount > 0 || chargerKw >= 22.0;
  bool get isLiveExternal => source == 'google_places' || source == 'osm_live';

  String get sourceLabel {
    switch (source) {
      case 'google_places':
        return 'Google Maps';
      case 'osm_live':
        return 'OSM Live';
      case 'host':
        return 'Host';
      default:
        return 'VoltRoute';
    }
  }

  factory StationModel.fromJson(Map<String, dynamic> j) => StationModel(
        stationId: j['station_id'] as String,
        name: j['name'] as String,
        lat: (j['lat'] as num).toDouble(),
        lng: (j['lng'] as num).toDouble(),
        totalSlots: (j['total_slots'] as num).toInt(),
        availableSlots: (j['available_slots'] as num).toInt(),
        fastChargerCount: (j['fast_charger_count'] as num).toInt(),
        chargingRate: (j['charging_rate'] as num).toDouble(),
        chargerKw: (j['charger_kw'] as num? ?? j['charging_rate'] as num).toDouble(),
        connectorType: j['connector_type'] as String? ?? 'Type2',
        compatible: j['compatible'] as bool? ?? true,
        pricing: j['pricing'] as String? ?? 'peak',
        pricePerKwh: (j['price_per_kwh'] as num).toDouble(),
        estimatedCost: (j['estimated_cost'] as num? ?? 0).toDouble(),
        rating: (j['rating'] as num).toDouble(),
        ratingCount: (j['rating_count'] as num? ?? 0).toInt(),
        image: j['image'] as String? ?? '',
        photoUrl: j['photo_url'] as String?,
        address: j['address'] as String? ?? '',
        stationType: j['station_type'] as String? ?? 'public',
        hostCategory: j['host_category'] as String?,
        hostName: j['host_name'] as String?,
        hostPhone: j['host_phone'] as String?,
        openFrom: j['open_from'] as String? ?? '00:00',
        openTo: j['open_to'] as String? ?? '23:59',
        isOpenNow: j['is_open_now'] as bool? ?? true,
        hostStatus: j['host_status'] as String? ?? 'available',
        verified: j['verified'] as bool? ?? true,
        isSlowCharger: j['is_slow_charger'] as bool? ?? false,
        lastResortRescue: j['last_resort_rescue'] as bool? ?? false,
        emergencyNote: j['emergency_note'] as String?,
        reasonTags: (j['reason_tags'] as List<dynamic>? ?? []).map((e) => e.toString()).toList(),
        source: j['source'] as String? ??
            ((j['station_type'] as String? ?? 'public') == 'host' ? 'host' : 'voltroute'),
        canBook: j['can_book'] as bool? ?? true,
        distanceKm: (j['distance_km'] as num).toDouble(),
        travelTimeMin: (j['travel_time_min'] as num).toDouble(),
        waitTimeMin: (j['wait_time_min'] as num).toDouble(),
        chargingTimeMin: (j['charging_time_min'] as num).toDouble(),
        reachable: j['reachable'] as bool? ?? true,
        score: (j['score'] as num? ?? 0).toDouble(),
      );

  Map<String, dynamic> toJson() => {
        'station_id': stationId,
        'name': name,
        'lat': lat,
        'lng': lng,
        'total_slots': totalSlots,
        'available_slots': availableSlots,
        'fast_charger_count': fastChargerCount,
        'charging_rate': chargingRate,
        'charger_kw': chargerKw,
        'connector_type': connectorType,
        'compatible': compatible,
        'pricing': pricing,
        'price_per_kwh': pricePerKwh,
        'estimated_cost': estimatedCost,
        'rating': rating,
        'rating_count': ratingCount,
        'image': image,
        'photo_url': photoUrl,
        'address': address,
        'station_type': stationType,
        'host_category': hostCategory,
        'host_name': hostName,
        'host_phone': hostPhone,
        'open_from': openFrom,
        'open_to': openTo,
        'is_open_now': isOpenNow,
        'host_status': hostStatus,
        'verified': verified,
        'is_slow_charger': isSlowCharger,
        'last_resort_rescue': lastResortRescue,
        'emergency_note': emergencyNote,
        'reason_tags': reasonTags,
        'source': source,
        'can_book': canBook,
        'distance_km': distanceKm,
        'travel_time_min': travelTimeMin,
        'wait_time_min': waitTimeMin,
        'charging_time_min': chargingTimeMin,
        'reachable': reachable,
        'score': score,
      };
}

class RecommendResult {
  final StationModel? best;
  final List<StationModel> ranked;
  final bool emergencyMode;
  final double remainingRangeKm;

  const RecommendResult({
    this.best,
    required this.ranked,
    required this.emergencyMode,
    required this.remainingRangeKm,
  });

  factory RecommendResult.fromJson(Map<String, dynamic> j) => RecommendResult(
        best: j['best'] != null ? StationModel.fromJson(j['best'] as Map<String, dynamic>) : null,
        ranked: (j['ranked'] as List<dynamic>? ?? [])
            .map((e) => StationModel.fromJson(e as Map<String, dynamic>))
            .toList(),
        emergencyMode: j['emergency_mode'] as bool? ?? false,
        remainingRangeKm: (j['remaining_range_km'] as num? ?? 0).toDouble(),
      );
}

class ExplainResult {
  final String explanation;
  final String source;

  const ExplainResult({required this.explanation, required this.source});

  factory ExplainResult.fromJson(Map<String, dynamic> j) => ExplainResult(
        explanation: j['explanation'] as String? ?? '',
        source: j['source'] as String? ?? 'fallback',
      );
}
