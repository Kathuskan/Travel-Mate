import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/core/theme.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:travel_mate/ui/app_shell.dart';

void main() {
  runApp(const TravelMateApp());
}

class TravelMateApp extends StatelessWidget {
  const TravelMateApp({
    super.key,
    this.apiClient,
    this.autoLoadCategories = true,
  });

  final TravelMateApiClient? apiClient;
  final bool autoLoadCategories;

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<DiscoveryProvider>(
      create: (_) => DiscoveryProvider(
        apiClient: apiClient ?? TravelMateApiClient(),
      ),
      child: MaterialApp(
        title: 'Travel Mate',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.lightTheme(),
        home: AppShell(autoLoadCategories: autoLoadCategories),
      ),
    );
  }
}
