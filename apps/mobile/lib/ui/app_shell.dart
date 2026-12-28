import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:travel_mate/ui/screens/destination_detail_screen.dart';
import 'package:travel_mate/ui/screens/explore_map_screen.dart';
import 'package:travel_mate/ui/screens/home_screen.dart';
import 'package:travel_mate/ui/widgets/location_picker_sheet.dart';
import 'package:travel_mate/ui/widgets/maplibre_canvas.dart';

class AppShell extends StatefulWidget {
  const AppShell({
    super.key,
    this.autoLoadCategories = true,
    this.mapCanvasBuilder,
    this.onLaunchUrl,
  });

  final bool autoLoadCategories;
  final MapCanvasBuilder? mapCanvasBuilder;
  final LaunchUrlCallback? onLaunchUrl;

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  @override
  void initState() {
    super.initState();
    if (widget.autoLoadCategories) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) {
          return;
        }
        context.read<DiscoveryProvider>().loadCategories();
      });
    }
  }

  Future<void> _handleNearMe() async {
    final provider = context.read<DiscoveryProvider>();
    final lookup = await provider.triggerNearMe();
    if (!mounted) {
      return;
    }

    if (!lookup.isGranted) {
      final beforeLocation = provider.activeLocation;
      await showModalBottomSheet<void>(
        context: context,
        isScrollControlled: true,
        builder: (_) => const LocationPickerSheet(),
      );
      if (!mounted) {
        return;
      }
      if (provider.activeLocation != beforeLocation || provider.activeLocation.isManual) {
        await provider.runNearMeAtActiveLocation();
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final provider = context.watch<DiscoveryProvider>();
    final selectedIndex = provider.activeTab == DiscoveryTab.home ? 0 : 1;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Travel Mate'),
        actions: [
          IconButton(
            tooltip: 'Refresh categories',
            onPressed: provider.isLoadingCategories
                ? null
                : () => provider.loadCategories(),
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: SafeArea(
        child: selectedIndex == 0
            ? HomeScreen(onLaunchUrl: widget.onLaunchUrl)
            : ExploreMapScreen(
                mapCanvasBuilder: widget.mapCanvasBuilder,
                onLaunchUrl: widget.onLaunchUrl,
              ),
      ),
      floatingActionButton: Semantics(
        button: true,
        label: 'Explore Near Me',
        child: FloatingActionButton.extended(
          key: const Key('near_me_fab'),
          tooltip: 'Explore Near Me',
          onPressed: provider.isRequestingLocation ? null : _handleNearMe,
          icon: const Icon(Icons.my_location),
          label: const Text('Near Me'),
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: selectedIndex,
        onDestinationSelected: (index) {
          provider.setActiveTab(
            index == 0 ? DiscoveryTab.home : DiscoveryTab.exploreMap,
          );
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.home_outlined),
            selectedIcon: Icon(Icons.home),
            label: 'Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.map_outlined),
            selectedIcon: Icon(Icons.map),
            label: 'Explore Map',
          ),
        ],
      ),
    );
  }
}
