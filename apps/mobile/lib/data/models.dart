import 'package:flutter/foundation.dart';

enum TravelMode {
  walking('walking'),
  driving('driving'),
  cycling('cycling');

  const TravelMode(this.apiValue);
  final String apiValue;

  static TravelMode fromApi(String value) {
    return TravelMode.values.firstWhere(
      (mode) => mode.apiValue == value,
      orElse: () => TravelMode.driving,
    );
  }
}

enum FeeType {
  free('free'),
  paid('paid'),
  both('both');

  const FeeType(this.apiValue);
  final String apiValue;
}

enum FeeStatus {
  free('free'),
  paid('paid'),
  unknown('unknown');

  const FeeStatus(this.apiValue);
  final String apiValue;

  static FeeStatus fromApi(String? value) {
    return FeeStatus.values.firstWhere(
      (status) => status.apiValue == value,
      orElse: () => FeeStatus.unknown,
    );
  }
}

enum SearchCompleteness {
  complete('complete'),
  partial('partial'),
  unavailable('unavailable');

  const SearchCompleteness(this.apiValue);
  final String apiValue;

  static SearchCompleteness fromApi(String? value) {
    return SearchCompleteness.values.firstWhere(
      (item) => item.apiValue == value,
      orElse: () => SearchCompleteness.unavailable,
    );
  }
}

double? _parseNullableDouble(Object? raw) {
  if (raw == null) {
    return null;
  }
  if (raw is num) {
    return raw.toDouble();
  }
  if (raw is String && raw.trim().isNotEmpty) {
    return double.tryParse(raw.trim());
  }
  return null;
}

DateTime? _parseNullableDateTime(Object? raw) {
  if (raw is String && raw.trim().isNotEmpty) {
    return DateTime.tryParse(raw.trim());
  }
  return null;
}

@immutable
class ApiError implements Exception {
  const ApiError({
    required this.statusCode,
    required this.errorCode,
    required this.message,
    this.requestId,
  });

  final int statusCode;
  final String errorCode;
  final String message;
  final String? requestId;

  @override
  String toString() => 'ApiError($statusCode, $errorCode): $message';
}

@immutable
class CategoryModel {
  const CategoryModel({
    required this.id,
    required this.name,
    required this.slug,
    this.parentId,
  });

  final String id;
  final String name;
  final String slug;
  final String? parentId;

  factory CategoryModel.fromJson(Map<String, dynamic> json) {
    return CategoryModel(
      id: json['id'] as String,
      name: json['name'] as String,
      slug: json['slug'] as String,
      parentId: json['parent_id'] as String?,
    );
  }
}

@immutable
class SearchRequest {
  const SearchRequest({
    required this.latitude,
    required this.longitude,
    this.keyword,
    this.radiusKm = 10.0,
    this.maxTravelMinutes,
    this.travelMode = TravelMode.driving,
    this.feeType = FeeType.both,
    this.categories,
    this.limit = 20,
    this.offset = 0,
  });

  final double latitude;
  final double longitude;
  final String? keyword;
  final double radiusKm;
  final double? maxTravelMinutes;
  final TravelMode travelMode;
  final FeeType feeType;
  final List<String>? categories;
  final int limit;
  final int offset;

  Map<String, dynamic> toJson() {
    return {
      'latitude': latitude,
      'longitude': longitude,
      if (keyword != null && keyword!.trim().isNotEmpty) 'keyword': keyword!.trim(),
      'radius_km': radiusKm,
      if (maxTravelMinutes != null) 'max_travel_minutes': maxTravelMinutes,
      'travel_mode': travelMode.apiValue,
      'fee_type': feeType.apiValue,
      if (categories != null && categories!.isNotEmpty) 'categories': categories,
      'limit': limit,
      'offset': offset,
    };
  }
}

@immutable
class DestinationSummary {
  const DestinationSummary({
    required this.id,
    required this.name,
    required this.district,
    required this.categories,
    required this.distanceKm,
    required this.travelMinutes,
    required this.travelMode,
    required this.feeStatus,
    required this.feeAmountLkr,
    required this.verificationStatus,
    required this.verifiedAt,
    required this.latitude,
    required this.longitude,
    required this.matchReasons,
    required this.score,
  });

  final String id;
  final String name;
  final String district;
  final List<String> categories;
  final double distanceKm;
  final double? travelMinutes;
  final TravelMode travelMode;
  final FeeStatus feeStatus;
  final double? feeAmountLkr;
  final String verificationStatus;
  final DateTime? verifiedAt;
  final double latitude;
  final double longitude;
  final List<String> matchReasons;
  final double score;

  factory DestinationSummary.fromJson(Map<String, dynamic> json) {
    return DestinationSummary(
      id: json['id'] as String,
      name: json['name'] as String,
      district: json['district'] as String,
      categories: List<String>.from((json['categories'] as List?) ?? const []),
      distanceKm: (json['distance_km'] as num).toDouble(),
      travelMinutes: _parseNullableDouble(json['travel_minutes']),
      travelMode: TravelMode.fromApi(json['travel_mode'] as String),
      feeStatus: FeeStatus.fromApi(json['fee_status'] as String?),
      feeAmountLkr: _parseNullableDouble(json['fee_amount_lkr']),
      verificationStatus: json['verification_status'] as String,
      verifiedAt: _parseNullableDateTime(json['verified_at']),
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      matchReasons: List<String>.from((json['match_reasons'] as List?) ?? const []),
      score: (json['score'] as num).toDouble(),
    );
  }
}

@immutable
class SearchResponse {
  const SearchResponse({
    required this.total,
    required this.limit,
    required this.offset,
    required this.completeness,
    required this.results,
    this.routingError,
    this.suggestions,
  });

  final int total;
  final int limit;
  final int offset;
  final SearchCompleteness completeness;
  final String? routingError;
  final List<DestinationSummary> results;
  final List<String>? suggestions;

  factory SearchResponse.fromJson(Map<String, dynamic> json) {
    final rawResults = (json['results'] as List?) ?? const [];
    final rawSuggestions = json['suggestions'] as List?;
    return SearchResponse(
      total: (json['total'] as num).toInt(),
      limit: (json['limit'] as num).toInt(),
      offset: (json['offset'] as num).toInt(),
      completeness: SearchCompleteness.fromApi(json['completeness'] as String?),
      routingError: json['routing_error'] as String?,
      results: rawResults
          .map((item) => DestinationSummary.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
      suggestions: rawSuggestions == null ? null : List<String>.from(rawSuggestions),
    );
  }
}

@immutable
class DestinationPhoto {
  const DestinationPhoto({
    required this.id,
    required this.license,
    this.objectKey,
    this.sourceUrl,
    this.attribution,
  });

  final String id;
  final String? objectKey;
  final String? sourceUrl;
  final String license;
  final String? attribution;

  factory DestinationPhoto.fromJson(Map<String, dynamic> json) {
    return DestinationPhoto(
      id: json['id'] as String,
      objectKey: json['object_key'] as String?,
      sourceUrl: json['source_url'] as String?,
      license: json['license'] as String,
      attribution: json['attribution'] as String?,
    );
  }
}

@immutable
class DestinationSource {
  const DestinationSource({
    required this.id,
    required this.sourceName,
    required this.license,
    this.sourceUrl,
    this.observedAt,
  });

  final String id;
  final String sourceName;
  final String? sourceUrl;
  final String license;
  final DateTime? observedAt;

  factory DestinationSource.fromJson(Map<String, dynamic> json) {
    return DestinationSource(
      id: json['id'] as String,
      sourceName: json['source_name'] as String,
      sourceUrl: json['source_url'] as String?,
      license: json['license'] as String,
      observedAt: _parseNullableDateTime(json['observed_at']),
    );
  }
}

@immutable
class DestinationDetail {
  const DestinationDetail({
    required this.id,
    required this.name,
    required this.district,
    required this.latitude,
    required this.longitude,
    required this.categories,
    required this.feeStatus,
    required this.verificationStatus,
    required this.dataQualityScore,
    required this.importedAt,
    required this.photos,
    required this.sources,
    this.description,
    this.feeAmountLkr,
    this.openingHours,
    this.facilities,
    this.accessibility,
    this.seasonalInfo,
    this.contactInfo,
    this.verifiedAt,
  });

  final String id;
  final String name;
  final String district;
  final String? description;
  final double latitude;
  final double longitude;
  final List<CategoryModel> categories;
  final FeeStatus feeStatus;
  final double? feeAmountLkr;
  final Map<String, dynamic>? openingHours;
  final List<String>? facilities;
  final Map<String, dynamic>? accessibility;
  final String? seasonalInfo;
  final String? contactInfo;
  final String verificationStatus;
  final double dataQualityScore;
  final DateTime importedAt;
  final DateTime? verifiedAt;
  final List<DestinationPhoto> photos;
  final List<DestinationSource> sources;

  factory DestinationDetail.fromJson(Map<String, dynamic> json) {
    final rawCategories = (json['categories'] as List?) ?? const [];
    final rawPhotos = (json['photos'] as List?) ?? const [];
    final rawSources = (json['sources'] as List?) ?? const [];
    final rawFacilities = json['facilities'] as List?;

    return DestinationDetail(
      id: json['id'] as String,
      name: json['name'] as String,
      district: json['district'] as String,
      description: json['description'] as String?,
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      categories: rawCategories
          .map((item) => CategoryModel.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
      feeStatus: FeeStatus.fromApi(json['fee_status'] as String?),
      feeAmountLkr: _parseNullableDouble(json['fee_amount_lkr']),
      openingHours: json['opening_hours'] as Map<String, dynamic>?,
      facilities: rawFacilities == null ? null : List<String>.from(rawFacilities),
      accessibility: json['accessibility'] as Map<String, dynamic>?,
      seasonalInfo: json['seasonal_info'] as String?,
      contactInfo: json['contact_info'] as String?,
      verificationStatus: json['verification_status'] as String,
      dataQualityScore: (json['data_quality_score'] as num).toDouble(),
      importedAt: DateTime.parse(json['imported_at'] as String),
      verifiedAt: _parseNullableDateTime(json['verified_at']),
      photos: rawPhotos
          .map((item) => DestinationPhoto.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
      sources: rawSources
          .map((item) => DestinationSource.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}
