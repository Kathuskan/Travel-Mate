import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:travel_mate/core/config.dart';
import 'package:travel_mate/data/models.dart';

class TravelMateApiClient {
  TravelMateApiClient({
    String? baseUrl,
    http.Client? client,
    Duration? timeout,
  })  : _baseUrl = (baseUrl ?? AppConfig.apiBaseUrl).replaceAll(RegExp(r'/+$'), ''),
        _client = client ?? http.Client(),
        _timeout = timeout ?? AppConfig.requestTimeout;

  final String _baseUrl;
  final http.Client _client;
  final Duration _timeout;

  Future<List<CategoryModel>> fetchCategories() async {
    final uri = Uri.parse('$_baseUrl/api/v1/categories');
    final decoded = await _send(() => _client.get(uri, headers: _headers));
    final list = decoded as List<dynamic>;
    return list
        .map((item) => CategoryModel.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<SearchResponse> search(SearchRequest request) async {
    final uri = Uri.parse('$_baseUrl/api/v1/search');
    final decoded = await _send(
      () => _client.post(
        uri,
        headers: _headers,
        body: jsonEncode(request.toJson()),
      ),
    );
    return SearchResponse.fromJson(decoded as Map<String, dynamic>);
  }

  Future<SearchResponse> fetchNearby({
    required double latitude,
    required double longitude,
    double radiusKm = 10.0,
    TravelMode travelMode = TravelMode.driving,
    int limit = 20,
    int offset = 0,
  }) async {
    final uri = Uri.parse('$_baseUrl/api/v1/nearby').replace(
      queryParameters: {
        'latitude': latitude.toString(),
        'longitude': longitude.toString(),
        'radius_km': radiusKm.toString(),
        'travel_mode': travelMode.apiValue,
        'limit': limit.toString(),
        'offset': offset.toString(),
      },
    );
    final decoded = await _send(() => _client.get(uri, headers: _headers));
    return SearchResponse.fromJson(decoded as Map<String, dynamic>);
  }

  Future<DestinationDetail> fetchDestinationDetail(String id) async {
    final uri = Uri.parse('$_baseUrl/api/v1/destinations/${Uri.encodeComponent(id)}');
    final decoded = await _send(() => _client.get(uri, headers: _headers));
    return DestinationDetail.fromJson(decoded as Map<String, dynamic>);
  }

  Map<String, String> get _headers => const {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
      };

  Future<dynamic> _send(Future<http.Response> Function() requestFn) async {
    http.Response response;
    try {
      response = await requestFn().timeout(_timeout);
    } on TimeoutException {
      throw const ApiError(
        statusCode: 504,
        errorCode: 'REQUEST_TIMEOUT',
        message: 'The request to Travel Mate timed out.',
      );
    } catch (err) {
      throw ApiError(
        statusCode: 0,
        errorCode: 'NETWORK_ERROR',
        message: 'Unable to connect to Travel Mate API: $err',
      );
    }

    dynamic decoded;
    if (response.body.isNotEmpty) {
      try {
        decoded = jsonDecode(response.body);
      } catch (_) {
        decoded = null;
      }
    }

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return decoded;
    }

    if (decoded is Map<String, dynamic>) {
      throw ApiError(
        statusCode: response.statusCode,
        errorCode: (decoded['error_code'] as String?) ?? 'HTTP_${response.statusCode}',
        message: (decoded['message'] as String?) ??
            'Request failed with HTTP ${response.statusCode}.',
        requestId: decoded['request_id'] as String?,
      );
    }

    throw ApiError(
      statusCode: response.statusCode,
      errorCode: 'HTTP_${response.statusCode}',
      message: 'Request failed with HTTP ${response.statusCode}.',
    );
  }

  void dispose() {
    _client.close();
  }
}
