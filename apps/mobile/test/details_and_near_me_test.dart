import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/main.dart';

http.Response _jsonResp(Object body, [int statusCode = 200]) {
  return http.Response(
    jsonEncode(body),
    statusCode,
    headers: {'content-type': 'application/json'},
  );
}

class _FakeGrantedGps implements LocationService {
  @override
  Future<LocationLookupResult> getCurrentLocation() async {
    return const LocationLookupResult(
      status: LocationPermissionStatus.granted,
      location: LocationResult(
        latitude: 7.2936,
        longitude: 80.6413,
        label: 'Current GPS Location',
        isManual: false,
      ),
    );
  }
}

class _FakeDeniedGps implements LocationService {
  @override
  Future<LocationLookupResult> getCurrentLocation() async {
    return const LocationLookupResult(
      status: LocationPermissionStatus.denied,
      message:
          'Location permission was denied. Select a pilot district or enter coordinates manually.',
    );
  }
}

void main() {
  group('DestinationDetailScreen & Explore Near Me', () {
    testWidgets(
      'tapping card opens DestinationDetailScreen, displays honest Unknown/Not verified, and launches Google Maps URI',
      (WidgetTester tester) async {
        Uri? launchedUri;

        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/categories') {
            return _jsonResp([]);
          }
          if (request.url.path == '/api/v1/search') {
            return _jsonResp({
              'total': 1,
              'limit': 20,
              'offset': 0,
              'completeness': 'complete',
              'results': [
                {
                  'id': 'dest-100',
                  'name': 'Bahirawakanda Vihara',
                  'district': 'Kandy',
                  'categories': ['religious-sites'],
                  'distance_km': 2.1,
                  'travel_minutes': 9.0,
                  'travel_mode': 'driving',
                  'fee_status': 'unknown',
                  'fee_amount_lkr': null,
                  'verification_status': 'verified',
                  'verified_at': '2026-12-20T10:00:00Z',
                  'latitude': 7.2909,
                  'longitude': 80.6290,
                  'match_reasons': ['Within your 10 km radius (2.1 km away)'],
                  'score': 0.8,
                },
              ],
            });
          }
          if (request.url.path == '/api/v1/destinations/dest-100') {
            return _jsonResp({
              'id': 'dest-100',
              'name': 'Bahirawakanda Vihara',
              'district': 'Kandy',
              'description': 'Hilltop Buddhist temple overlooking Kandy.',
              'latitude': 7.2909,
              'longitude': 80.6290,
              'categories': [
                {
                  'id': 'cat-1',
                  'name': 'Religious Sites',
                  'slug': 'religious-sites',
                  'parent_id': null,
                },
              ],
              'fee_status': 'unknown',
              'fee_amount_lkr': null,
              'opening_hours': null,
              'facilities': null,
              'accessibility': null,
              'seasonal_info': null,
              'contact_info': null,
              'verification_status': 'verified',
              'data_quality_score': 0.5,
              'imported_at': '2026-12-18T08:00:00Z',
              'verified_at': '2026-12-20T10:00:00Z',
              'photos': [],
              'sources': [
                {
                  'id': 'src-1',
                  'source_name': 'OpenStreetMap',
                  'source_url': 'https://www.openstreetmap.org',
                  'license': 'ODbL-1.0',
                  'observed_at': '2026-12-18T08:00:00Z',
                },
              ],
            });
          }
          return _jsonResp({'error_code': 'NOT_FOUND', 'message': 'Not found'}, 404);
        });

        await tester.pumpWidget(
          TravelMateApp(
            apiClient: TravelMateApiClient(
              baseUrl: 'http://example.test',
              client: mockClient,
            ),
            locationService: _FakeGrantedGps(),
            onLaunchUrl: (uri) async {
              launchedUri = uri;
              return true;
            },
          ),
        );
        await tester.pumpAndSettle();

        // Run search and tap the destination card
        await tester.tap(find.byKey(const Key('run_search_button')));
        await tester.pumpAndSettle();

        await tester.tap(find.byKey(const Key('destination_card_dest-100')));
        await tester.pumpAndSettle();

        // Verify detail fields & honest unknowns
        expect(find.text('Hilltop Buddhist temple overlooking Kandy.'), findsOneWidget);
        expect(find.text('Unknown'), findsOneWidget);

        // Scroll down so Accessibility, Verification section, and Get Directions are visible
        await tester.scrollUntilVisible(
          find.byKey(const Key('get_directions_button')),
          200,
          scrollable: find.byType(Scrollable).first,
        );
        await tester.pumpAndSettle();

        expect(find.text('Not verified'), findsWidgets);
        expect(find.text('Last verified: 2026-12-20'), findsOneWidget);
        expect(find.textContaining('OpenStreetMap (ODbL-1.0)'), findsOneWidget);

        // Tap Get Directions -> invokes onLaunchUrl with exact Google Maps URI
        await tester.tap(find.byKey(const Key('get_directions_button')));
        await tester.pumpAndSettle();

        expect(
          launchedUri.toString(),
          'https://www.google.com/maps/dir/?api=1&destination=7.2909,80.629',
        );
      },
    );

    testWidgets(
      'Near Me button applies 10 km / all categories / both fees and calls GET /api/v1/nearby',
      (WidgetTester tester) async {
        Uri? capturedNearbyUri;

        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/categories') {
            return _jsonResp([
              {
                'id': 'cat-1',
                'name': 'Beaches',
                'slug': 'beaches',
                'parent_id': null,
              },
            ]);
          }
          if (request.url.path == '/api/v1/nearby') {
            capturedNearbyUri = request.url;
            return _jsonResp({
              'total': 1,
              'limit': 20,
              'offset': 0,
              'completeness': 'complete',
              'results': [
                {
                  'id': 'near-1',
                  'name': 'Kandy Lake',
                  'district': 'Kandy',
                  'categories': ['parks-recreation'],
                  'distance_km': 0.8,
                  'travel_minutes': 5.0,
                  'travel_mode': 'driving',
                  'fee_status': 'free',
                  'fee_amount_lkr': null,
                  'verification_status': 'verified',
                  'verified_at': '2026-12-22T09:00:00Z',
                  'latitude': 7.2914,
                  'longitude': 80.6425,
                  'match_reasons': ['Within your 10 km radius (0.8 km away)'],
                  'score': 0.9,
                },
              ],
            });
          }
          return _jsonResp({'total': 0, 'limit': 20, 'offset': 0, 'completeness': 'complete', 'results': []});
        });

        await tester.pumpWidget(
          TravelMateApp(
            apiClient: TravelMateApiClient(
              baseUrl: 'http://example.test',
              client: mockClient,
            ),
            locationService: _FakeGrantedGps(),
          ),
        );
        await tester.pumpAndSettle();

        // First set non-default filters (select a category)
        await tester.tap(find.byKey(const Key('category_tile_beaches')));
        await tester.pumpAndSettle();
        expect(find.text('1 categories'), findsOneWidget);

        // Tap floating Near Me button -> resets filters & fetches /api/v1/nearby?radius_km=10.0
        await tester.tap(find.byKey(const Key('near_me_fab')));
        await tester.pumpAndSettle();

        expect(capturedNearbyUri, isNotNull);
        expect(capturedNearbyUri!.path, '/api/v1/nearby');
        expect(capturedNearbyUri!.queryParameters['radius_km'], '10.0');
        expect(capturedNearbyUri!.queryParameters['latitude'], '7.2936');
        expect(capturedNearbyUri!.queryParameters['longitude'], '80.6413');
        expect(find.text('1 categories'), findsNothing);
        expect(find.text('All fees'), findsOneWidget);
        expect(find.text('Kandy Lake'), findsOneWidget);
      },
    );

    testWidgets(
      'Near Me opens LocationPickerSheet when GPS is denied and runs nearby on manual selection',
      (WidgetTester tester) async {
        Uri? capturedNearbyUri;

        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/categories') {
            return _jsonResp([]);
          }
          if (request.url.path == '/api/v1/nearby') {
            capturedNearbyUri = request.url;
            return _jsonResp({
              'total': 1,
              'limit': 20,
              'offset': 0,
              'completeness': 'complete',
              'results': [
                {
                  'id': 'galle-1',
                  'name': 'Galle Dutch Fort',
                  'district': 'Galle',
                  'categories': ['historical-cultural'],
                  'distance_km': 1.1,
                  'travel_minutes': 6.0,
                  'travel_mode': 'driving',
                  'fee_status': 'free',
                  'fee_amount_lkr': null,
                  'verification_status': 'verified',
                  'verified_at': '2026-12-22T09:00:00Z',
                  'latitude': 6.0267,
                  'longitude': 80.2170,
                  'match_reasons': ['Within your 10 km radius (1.1 km away)'],
                  'score': 0.91,
                },
              ],
            });
          }
          return _jsonResp([]);
        });

        await tester.pumpWidget(
          TravelMateApp(
            apiClient: TravelMateApiClient(
              baseUrl: 'http://example.test',
              client: mockClient,
            ),
            locationService: _FakeDeniedGps(),
          ),
        );
        await tester.pumpAndSettle();

        // Tap Near Me -> GPS denied -> LocationPickerSheet opens immediately
        await tester.tap(find.byKey(const Key('near_me_fab')));
        await tester.pumpAndSettle();

        expect(find.text('Choose Starting Location'), findsOneWidget);
        expect(find.byKey(const Key('gps_denial_notice')), findsOneWidget);

        // Pick Galle preset -> runs GET /api/v1/nearby around Galle
        await tester.tap(find.byKey(const Key('preset_Galle')));
        await tester.pumpAndSettle();

        expect(capturedNearbyUri, isNotNull);
        expect(capturedNearbyUri!.path, '/api/v1/nearby');
        expect(capturedNearbyUri!.queryParameters['latitude'], '6.0535');
        expect(capturedNearbyUri!.queryParameters['longitude'], '80.221');
        expect(capturedNearbyUri!.queryParameters['radius_km'], '10.0');
        expect(find.text('Galle Dutch Fort'), findsOneWidget);
      },
    );
  });
}
