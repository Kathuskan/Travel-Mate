import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/main.dart';

http.Response _jsonResp(Object body, [int statusCode = 200]) {
  return http.Response(
    jsonEncode(body),
    statusCode,
    headers: {'content-type': 'application/json'},
  );
}

void main() {
  group('SearchResultsSection & DestinationCard', () {
    testWidgets('renders loading skeleton cards while search is in-flight', (
      WidgetTester tester,
    ) async {
      final completer = Completer<http.Response>();

      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/categories') {
          return _jsonResp([]);
        }
        return completer.future;
      });

      await tester.pumpWidget(
        TravelMateApp(
          apiClient: TravelMateApiClient(
            baseUrl: 'http://example.test',
            client: mockClient,
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('run_search_button')));
      await tester.pump();

      expect(find.byKey(const Key('search_loading_skeleton')), findsOneWidget);
      expect(find.text('Searching verified destinations...'), findsOneWidget);

      completer.complete(
        _jsonResp({
          'total': 0,
          'limit': 20,
          'offset': 0,
          'completeness': 'complete',
          'results': [],
        }),
      );
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('search_loading_skeleton')), findsNothing);
    });

    testWidgets(
      'renders distance, estimated travel time, match_reasons, and honest Unknown fee badge',
      (WidgetTester tester) async {
        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/categories') {
            return _jsonResp([]);
          }
          return _jsonResp({
            'total': 1,
            'limit': 20,
            'offset': 0,
            'completeness': 'complete',
            'results': [
              {
                'id': '11111111-1111-1111-1111-111111111111',
                'name': 'Bahirawakanda Vihara',
                'district': 'Kandy',
                'categories': ['religious-sites'],
                'distance_km': 6.0,
                'travel_minutes': 20.0,
                'travel_mode': 'cycling',
                'fee_status': 'unknown',
                'fee_amount_lkr': null,
                'verification_status': 'verified',
                'verified_at': '2026-12-20T10:00:00Z',
                'latitude': 7.2909,
                'longitude': 80.6290,
                'match_reasons': [
                  'Within your 10 km radius (6.0 km away)',
                  'Estimated 20 min by cycling (within 30 min limit)',
                ],
                'score': 0.82,
              },
            ],
          });
        });

        await tester.pumpWidget(
          TravelMateApp(
            apiClient: TravelMateApiClient(
              baseUrl: 'http://example.test',
              client: mockClient,
            ),
          ),
        );
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('run_search_button')));
        await tester.pumpAndSettle();

        expect(find.text('1 matching place'), findsOneWidget);
        expect(find.text('Bahirawakanda Vihara'), findsOneWidget);
        expect(find.text('6.0 km'), findsOneWidget);
        expect(find.text('Est. 20 min · cycling'), findsOneWidget);
        expect(find.text('Within your 10 km radius (6.0 km away)'), findsOneWidget);
        expect(
          find.text('Estimated 20 min by cycling (within 30 min limit)'),
          findsOneWidget,
        );
        expect(find.text('Verified: 2026-12-20'), findsOneWidget);

        // Honest Unknowns: unknown fee badge is shown, never 'Free'
        expect(find.byKey(const Key('fee_badge_unknown')), findsOneWidget);
        expect(find.byKey(const Key('fee_badge_free')), findsNothing);
        expect(find.text('Unknown'), findsOneWidget);
      },
    );

    testWidgets(
      'empty results render filter explanation, suggestions, and Adjust Filters button',
      (WidgetTester tester) async {
        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/categories') {
            return _jsonResp([]);
          }
          return _jsonResp({
            'total': 0,
            'limit': 20,
            'offset': 0,
            'completeness': 'complete',
            'results': [],
            'suggestions': [
              'Try increasing your search radius beyond 10 km.',
              "Try setting fee filter to 'both' to include paid and unconfirmed-fee destinations.",
            ],
          });
        });

        await tester.pumpWidget(
          TravelMateApp(
            apiClient: TravelMateApiClient(
              baseUrl: 'http://example.test',
              client: mockClient,
            ),
          ),
        );
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('run_search_button')));
        await tester.pumpAndSettle();

        expect(find.byKey(const Key('empty_results_card')), findsOneWidget);
        expect(
          find.text('No verified destinations match all active filters'),
          findsOneWidget,
        );
        expect(
          find.text('Try increasing your search radius beyond 10 km.'),
          findsOneWidget,
        );
        expect(find.byKey(const Key('empty_adjust_filters_button')), findsOneWidget);
      },
    );

    testWidgets(
      'completeness=unavailable renders routing banner with Retry and zero fabricated durations',
      (WidgetTester tester) async {
        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/categories') {
            return _jsonResp([]);
          }
          return _jsonResp({
            'total': 1,
            'limit': 20,
            'offset': 0,
            'completeness': 'unavailable',
            'routing_error': 'OpenRouteService request timed out.',
            'results': [
              {
                'id': '22222222-2222-2222-2222-222222222222',
                'name': 'Kandy Lake',
                'district': 'Kandy',
                'categories': ['parks-recreation'],
                'distance_km': 1.2,
                'travel_minutes': null,
                'travel_mode': 'driving',
                'fee_status': 'free',
                'fee_amount_lkr': null,
                'verification_status': 'verified',
                'verified_at': '2026-12-22T08:00:00Z',
                'latitude': 7.2914,
                'longitude': 80.6425,
                'match_reasons': [
                  'Within your 10 km radius (1.2 km away)',
                  'Free entrance',
                ],
                'score': 0.51,
              },
            ],
          });
        });

        await tester.pumpWidget(
          TravelMateApp(
            apiClient: TravelMateApiClient(
              baseUrl: 'http://example.test',
              client: mockClient,
            ),
          ),
        );
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('run_search_button')));
        await tester.pumpAndSettle();

        expect(find.byKey(const Key('routing_status_banner')), findsOneWidget);
        expect(
          find.text('Live travel times are temporarily unavailable'),
          findsOneWidget,
        );
        expect(find.byKey(const Key('routing_retry_button')), findsOneWidget);
        expect(find.text('Travel time unavailable'), findsOneWidget);
        expect(find.textContaining('Est.'), findsNothing);
      },
    );

    testWidgets('network or API error renders error card with Retry button', (
      WidgetTester tester,
    ) async {
      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/categories') {
          return _jsonResp([]);
        }
        return _jsonResp(
          {
            'error_code': 'INTERNAL_ERROR',
            'message': 'Backend database unavailable.',
            'request_id': 'req-999',
          },
          503,
        );
      });

      await tester.pumpWidget(
        TravelMateApp(
          apiClient: TravelMateApiClient(
            baseUrl: 'http://example.test',
            client: mockClient,
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.tap(find.byKey(const Key('run_search_button')));
      await tester.pumpAndSettle();

      expect(find.byKey(const Key('search_error_card')), findsOneWidget);
      expect(find.textContaining('INTERNAL_ERROR'), findsOneWidget);
      expect(find.byKey(const Key('search_error_retry_button')), findsOneWidget);
    });
  });
}
