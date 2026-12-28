import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/main.dart';

class _FakeDeniedLocationService implements LocationService {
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
  group('HomeScreen location picker & filter sheet', () {
    testWidgets(
      'shows GPS denial explanation and allows selecting manual Galle preset',
      (WidgetTester tester) async {
        final mockClient = MockClient((request) async {
          return http.Response(
            jsonEncode([
              {
                'id': '11111111-1111-1111-1111-111111111111',
                'name': 'Beaches',
                'slug': 'beaches',
                'parent_id': null,
              },
            ]),
            200,
            headers: {'content-type': 'application/json'},
          );
        });

        await tester.pumpWidget(
          TravelMateApp(
            apiClient: TravelMateApiClient(
              baseUrl: 'http://example.test',
              client: mockClient,
            ),
            locationService: _FakeDeniedLocationService(),
          ),
        );
        await tester.pumpAndSettle();

        // Default preset is Kandy
        expect(find.text('Kandy'), findsOneWidget);

        // Open location picker sheet
        await tester.tap(find.byKey(const Key('location_selector_bar')));
        await tester.pumpAndSettle();

        // Request GPS -> denied
        await tester.tap(find.byKey(const Key('use_gps_button')));
        await tester.pumpAndSettle();

        expect(find.byKey(const Key('gps_denial_notice')), findsOneWidget);
        expect(
          find.descendant(
            of: find.byKey(const Key('gps_denial_notice')),
            matching: find.textContaining('Location permission was denied'),
          ),
          findsOneWidget,
        );

        // Immediately pick manual Galle preset
        await tester.tap(find.byKey(const Key('preset_Galle')));
        await tester.pumpAndSettle();

        expect(find.text('Galle'), findsOneWidget);
        expect(find.textContaining('6.0535'), findsOneWidget);
      },
    );

    testWidgets(
      'FilterBottomSheet distinguishes Radius vs Max Travel Time and sends exact SearchRequest',
      (WidgetTester tester) async {
        Map<String, dynamic>? capturedSearchBody;

        final mockClient = MockClient((request) async {
          if (request.url.path == '/api/v1/categories') {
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
          }

          if (request.url.path == '/api/v1/search') {
            capturedSearchBody = jsonDecode(request.body) as Map<String, dynamic>;
            return http.Response(
              jsonEncode({
                'total': 2,
                'limit': 20,
                'offset': 0,
                'completeness': 'complete',
                'results': [],
              }),
              200,
              headers: {'content-type': 'application/json'},
            );
          }

          return http.Response('Not found', 404);
        });

        await tester.pumpWidget(
          TravelMateApp(
            apiClient: TravelMateApiClient(
              baseUrl: 'http://example.test',
              client: mockClient,
            ),
            locationService: _FakeDeniedLocationService(),
          ),
        );
        await tester.pumpAndSettle();

        // Open Filter Bottom Sheet
        await tester.tap(find.byKey(const Key('open_filters_button')));
        await tester.pumpAndSettle();

        // Verify explicit Radius vs Max Travel Time distinction copy
        expect(
          find.text('How far away the destination is geographically (straight-line).'),
          findsOneWidget,
        );
        expect(
          find.text('Maximum estimated one-way journey time.'),
          findsOneWidget,
        );

        // Enable Max Travel Time (defaults to 30 min)
        await tester.tap(find.byKey(const Key('max_travel_time_switch')));
        await tester.pumpAndSettle();
        expect(find.text('Up to 30 min'), findsOneWidget);

        // Select Cycling mode
        await tester.tap(find.text('Cycling'));
        await tester.pumpAndSettle();

        // Select Free fee type
        await tester.tap(find.text('Free'));
        await tester.pumpAndSettle();

        // Select Nature & Waterfalls category inside filter sheet
        await tester.ensureVisible(find.byKey(const Key('filter_cat_nature-waterfalls')));
        await tester.tap(find.byKey(const Key('filter_cat_nature-waterfalls')));
        await tester.pumpAndSettle();

        // Apply filters -> triggers SearchRequest
        await tester.ensureVisible(find.byKey(const Key('apply_filters_button')));
        await tester.tap(find.byKey(const Key('apply_filters_button')));
        await tester.pumpAndSettle();

        expect(capturedSearchBody, isNotNull);
        expect(capturedSearchBody!['latitude'], PilotLocationPresets.kandy.latitude);
        expect(capturedSearchBody!['longitude'], PilotLocationPresets.kandy.longitude);
        expect(capturedSearchBody!['radius_km'], 10.0);
        expect(capturedSearchBody!['max_travel_minutes'], 30.0);
        expect(capturedSearchBody!['travel_mode'], 'cycling');
        expect(capturedSearchBody!['fee_type'], 'free');
        expect(capturedSearchBody!['categories'], ['nature-waterfalls']);

        expect(
          find.text('Found 2 verified destinations (complete).'),
          findsOneWidget,
        );
      },
    );
  });
}
