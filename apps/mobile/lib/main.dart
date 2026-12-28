import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/core/theme.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:travel_mate/ui/app_shell.dart';
import 'package:travel_mate/ui/screens/destination_detail_screen.dart';
import 'package:travel_mate/ui/widgets/maplibre_canvas.dart';

void main() {
  runApp(const TravelMateApp());
}

class TravelMateApp extends StatelessWidget {
  const TravelMateApp({
    super.key,
    this.apiClient,
    this.locationService,
    this.mapCanvasBuilder,
    this.onLaunchUrl,
    this.autoLoadCategories = true,
  });

  final TravelMateApiClient? apiClient;
  final LocationService? locationService;
  final MapCanvasBuilder? mapCanvasBuilder;
  final LaunchUrlCallback? onLaunchUrl;
  final bool autoLoadCategories;

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<DiscoveryProvider>(
      create: (_) => DiscoveryProvider(
        apiClient: apiClient ?? TravelMateApiClient(),
        locationService: locationService,
      ),
      child: MaterialApp(
        title: 'Travel Mate',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.lightTheme(),
        home: AppShell(
          autoLoadCategories: autoLoadCategories,
          mapCanvasBuilder: mapCanvasBuilder,
          onLaunchUrl: onLaunchUrl,
        ),
      ),
    );
  }
}
