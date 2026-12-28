import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/main.dart';

class _FakeGrantedLocationService implements LocationService {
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

void main() {
  testWidgets(
    'AppShell renders Home & Explore Map tabs, floating Near Me button, and categories',
    (WidgetTester tester) async {
      var nearbyCalled = false;

      final mockClient = MockClient((request) async {
        if (request.url.path == '/api/v1/nearby') {
          nearbyCalled = true;
          return http.Response(
            jsonEncode({
              'total': 0,
              'limit': 20,
              'offset': 0,
              'completeness': 'complete',
              'results': [],
            }),
            200,
            headers: {'content-type': 'application/json'},
          );
        }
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
              'name': 'Historical & Cultural',
              'slug': 'historical-cultural',
              'parent_id': null,
            },
          ]),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apiClient = TravelMateApiClient(
        baseUrl: 'http://example.test',
        client: mockClient,
      );

      await tester.pumpWidget(
        TravelMateApp(
          apiClient: apiClient,
          locationService: _FakeGrantedLocationService(),
          mapCanvasBuilder: (
            context, {
            required origin,
            required radiusKm,
            required destinations,
            required selectedDestinationId,
            required onSelectDestination,
            required onSearchThisArea,
          }) =>
              const SizedBox(key: Key('stub_map_canvas')),
        ),
      );
      await tester.pumpAndSettle();

      // P0-only navigation: Home and Explore Map tabs (no Saved/Profile tabs)
      expect(find.text('Home'), findsOneWidget);
      expect(find.text('Explore Map'), findsOneWidget);
      expect(find.text('Saved'), findsNothing);
      expect(find.text('Profile'), findsNothing);

      // Loaded categories rendered on Home
      expect(find.text('Nature & Waterfalls'), findsOneWidget);
      expect(find.text('Historical & Cultural'), findsOneWidget);

      // Floating Near Me button triggers live /api/v1/nearby
      final nearMeFinder = find.byKey(const Key('near_me_fab'));
      expect(nearMeFinder, findsOneWidget);
      expect(find.text('Near Me'), findsOneWidget);

      await tester.tap(nearMeFinder);
      await tester.pumpAndSettle();
      expect(nearbyCalled, isTrue);

      // Switch to Explore Map tab
      await tester.tap(find.text('Explore Map'));
      await tester.pumpAndSettle();
      expect(find.byKey(const Key('stub_map_canvas')), findsOneWidget);
      expect(find.byKey(const Key('map_to_list_button')), findsOneWidget);
    },
  );
}
