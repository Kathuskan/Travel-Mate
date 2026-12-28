import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/data/models.dart';

void main() {
  group('TravelMateApiClient', () {
    test('fetchCategories parses category list from /api/v1/categories', () async {
      final mockClient = MockClient((request) async {
        expect(request.method, 'GET');
        expect(request.url.path, '/api/v1/categories');
        return http.Response(
          jsonEncode([
            {
              'id': '11111111-1111-1111-1111-111111111111',
              'name': 'Nature & Waterfalls',
              'slug': 'nature-waterfalls',
              'parent_id': null,
            },
            {
              'id': '22222222-2222-2222-2222-222222222222',
              'name': 'Beaches',
              'slug': 'beaches',
              'parent_id': null,
            },
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final api = TravelMateApiClient(
        baseUrl: 'http://example.test',
        client: mockClient,
      );

      final categories = await api.fetchCategories();
      expect(categories, hasLength(2));
      expect(categories.first.slug, 'nature-waterfalls');
      expect(categories.first.parentId, isNull);
    });

    test(
      'search preserves completeness=unavailable, null travel_minutes, and unknown fee',
      () async {
        final mockClient = MockClient((request) async {
          expect(request.method, 'POST');
          expect(request.url.path, '/api/v1/search');

          final body = jsonDecode(request.body) as Map<String, dynamic>;
          expect(body['travel_mode'], 'cycling');
          expect(body['fee_type'], 'both');

          return http.Response(
            jsonEncode({
              'total': 1,
              'limit': 20,
              'offset': 0,
              'completeness': 'unavailable',
              'routing_error': 'OpenRouteService timed out.',
              'results': [
                {
                  'id': '33333333-3333-3333-3333-333333333333',
                  'name': 'Bahirawakanda Vihara',
                  'district': 'Kandy',
                  'categories': ['religious-sites'],
                  'distance_km': 2.4,
                  'travel_minutes': null,
                  'travel_mode': 'cycling',
                  'fee_status': 'unknown',
                  'fee_amount_lkr': null,
                  'verification_status': 'verified',
                  'verified_at': '2026-12-20T10:00:00Z',
                  'latitude': 7.2909,
                  'longitude': 80.6290,
                  'match_reasons': ['Within your 10 km radius (2.4 km away)'],
                  'score': 0.45,
                },
              ],
              'suggestions': ['Try again shortly when routing is available.'],
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        });

        final api = TravelMateApiClient(
          baseUrl: 'http://example.test',
          client: mockClient,
        );

        final response = await api.search(
          const SearchRequest(
            latitude: 7.2936,
            longitude: 80.6413,
            radiusKm: 10,
            travelMode: TravelMode.cycling,
            feeType: FeeType.both,
          ),
        );

        expect(response.completeness, SearchCompleteness.unavailable);
        expect(response.routingError, 'OpenRouteService timed out.');
        expect(response.results, hasLength(1));

        final first = response.results.first;
        expect(first.travelMinutes, isNull);
        expect(first.feeStatus, FeeStatus.unknown);
        expect(first.feeAmountLkr, isNull);
        expect(response.suggestions, isNotEmpty);
      },
    );

    test('parses structured backend error payload into ApiError', () async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({
            'error_code': 'DESTINATION_NOT_FOUND',
            'message': 'Verified destination not found.',
            'request_id': 'req-1234',
          }),
          404,
          headers: {'content-type': 'application/json'},
        );
      });

      final api = TravelMateApiClient(
        baseUrl: 'http://example.test',
        client: mockClient,
      );

      await expectLater(
        () => api.fetchDestinationDetail('missing-id'),
        throwsA(
          isA<ApiError>()
              .having((e) => e.statusCode, 'statusCode', 404)
              .having((e) => e.errorCode, 'errorCode', 'DESTINATION_NOT_FOUND')
              .having((e) => e.requestId, 'requestId', 'req-1234'),
        ),
      );
    });
  });
}
