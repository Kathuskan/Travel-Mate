import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/data/models.dart';
import 'package:travel_mate/main.dart';

http.Response _jsonResp(Object body) {
  return http.Response(
    jsonEncode(body),
    200,
    headers: {'content-type': 'application/json'},
  );
}

Widget _stubMapCanvas(
  BuildContext context, {
  required LocationResult origin,
  required double radiusKm,
  required List<DestinationSummary> destinations,
  required String? selectedDestinationId,
  required ValueChanged<DestinationSummary> onSelectDestination,
  required void Function(double lat, double lng) onSearchThisArea,
}) {
  return Container(
    key: const Key('stub_map_canvas'),
    color: const Color(0xFFE0F2FE),
    child: Center(
      child: Wrap(
        spacing: 8,
        children: destinations
            .map(
              (dest) => ElevatedButton(
                key: Key('stub_marker_${dest.id}'),
                onPressed: () => onSelectDestination(dest),
                child: Text('Marker: ${dest.name}'),
              ),
            )
            .toList(growable: false),
      ),
    ),
  );
}

void main() {
  group('ExploreMapScreen', () {
    testWidgets(
      'tapping marker opens preview card and List/Map switch preserves filters & results',
      (WidgetTester tester) async {
        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/categories') {
            return _jsonResp([
              {
                'id': '11111111-1111-1111-1111-111111111111',
                'name': 'Parks & Recreation',
                'slug': 'parks-recreation',
                'parent_id': null,
              },
            ]);
          }
          return _jsonResp({
            'total': 1,
            'limit': 20,
            'offset': 0,
            'completeness': 'complete',
            'results': [
              {
                'id': 'dest-1',
                'name': 'Kandy Lake',
                'district': 'Kandy',
                'categories': ['parks-recreation'],
                'distance_km': 2.5,
                'travel_minutes': 12.0,
                'travel_mode': 'cycling',
                'fee_status': 'free',
                'fee_amount_lkr': null,
                'verification_status': 'verified',
                'verified_at': '2026-12-20T10:00:00Z',
                'latitude': 7.2914,
                'longitude': 80.6425,
                'match_reasons': [
                  'Within your 10 km radius (2.5 km away)',
                  'Estimated 12 min by cycling',
                  'Free entrance',
                ],
                'score': 0.88,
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
            mapCanvasBuilder: _stubMapCanvas,
          ),
        );
        await tester.pumpAndSettle();

        // Set Cycling + Free filters via FilterBottomSheet and run search
        await tester.tap(find.byKey(const Key('open_filters_button')));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Cycling'));
        await tester.tap(find.text('Free'));
        await tester.ensureVisible(find.byKey(const Key('apply_filters_button')));
        await tester.tap(find.byKey(const Key('apply_filters_button')));
        await tester.pumpAndSettle();

        // Confirm result appears in List view first
        expect(find.text('Kandy Lake'), findsOneWidget);

        // Switch to Map View via Results header button
        await tester.ensureVisible(find.byKey(const Key('results_map_toggle_button')));
        await tester.tap(find.byKey(const Key('results_map_toggle_button')));
        await tester.pumpAndSettle();

        // Filters preserved on Map View top bar
        expect(find.text('Radius: 10 km'), findsOneWidget);
        expect(find.text('cycling'), findsOneWidget);
        expect(find.text('Fee: free'), findsOneWidget);

        // Tap destination marker -> floating Destination Preview Card opens
        await tester.tap(find.byKey(const Key('stub_marker_dest-1')));
        await tester.pumpAndSettle();

        expect(find.byKey(const Key('map_preview_card')), findsOneWidget);
        expect(find.text('Kandy Lake'), findsOneWidget);
        expect(find.text('2.5 km · Est. 12 min · cycling'), findsOneWidget);
        expect(find.text('Free entrance'), findsOneWidget);
        expect(
          find.byKey(const Key('map_preview_view_details_button')),
          findsOneWidget,
        );

        // Switch back to List View -> filters and results remain intact
        await tester.tap(find.byKey(const Key('map_to_list_button')));
        await tester.pumpAndSettle();

        expect(find.text('Kandy Lake'), findsOneWidget);
        expect(find.text('Cycling'), findsOneWidget);
        expect(find.text('Free only'), findsOneWidget);
      },
    );

    testWidgets(
      'routing unavailable shows honest banner on map without fabricated durations',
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
            'routing_error': 'Routing provider timed out.',
            'results': [
              {
                'id': 'dest-2',
                'name': 'Galle Dutch Fort',
                'district': 'Galle',
                'categories': ['historical-cultural'],
                'distance_km': 1.5,
                'travel_minutes': null,
                'travel_mode': 'driving',
                'fee_status': 'unknown',
                'fee_amount_lkr': null,
                'verification_status': 'verified',
                'verified_at': '2026-12-21T10:00:00Z',
                'latitude': 6.0267,
                'longitude': 80.2170,
                'match_reasons': ['Within your 10 km radius (1.5 km away)'],
                'score': 0.50,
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
            mapCanvasBuilder: _stubMapCanvas,
          ),
        );
        await tester.pumpAndSettle();

        // Run search and switch to Explore Map tab
        await tester.tap(find.byKey(const Key('run_search_button')));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Explore Map'));
        await tester.pumpAndSettle();

        expect(find.byKey(const Key('map_routing_banner')), findsOneWidget);
        expect(
          find.text('Live travel times are temporarily unavailable.'),
          findsOneWidget,
        );

        // Tap marker -> shows "Travel time unavailable" (zero fabricated durations)
        await tester.tap(find.byKey(const Key('stub_marker_dest-2')));
        await tester.pumpAndSettle();

        expect(find.text('1.5 km · Travel time unavailable'), findsOneWidget);
        expect(find.textContaining('Est.'), findsNothing);
      },
    );
  });
}
