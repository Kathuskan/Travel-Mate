import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:travel_mate/state/discovery_provider.dart';
import 'package:travel_mate/ui/screens/explore_map_screen.dart';
import 'package:travel_mate/ui/screens/home_screen.dart';
import 'package:travel_mate/ui/widgets/maplibre_canvas.dart';

class AppShell extends StatefulWidget {
  const AppShell({
    super.key,
    this.autoLoadCategories = true,
    this.mapCanvasBuilder,
  });

  final bool autoLoadCategories;
  final MapCanvasBuilder? mapCanvasBuilder;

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
            ? const HomeScreen()
            : ExploreMapScreen(mapCanvasBuilder: widget.mapCanvasBuilder),
      ),
      floatingActionButton: Semantics(
        button: true,
        label: 'Explore Near Me',
        child: FloatingActionButton.extended(
          key: const Key('near_me_fab'),
          tooltip: 'Explore Near Me',
          onPressed: () {
            provider.triggerNearMe();
            ScaffoldMessenger.of(context)
              ..hideCurrentSnackBar()
              ..showSnackBar(
                SnackBar(
                  content: Text(
                    provider.nearMeStatusMessage ??
                        'Explore Near Me requested.',
                  ),
                ),
              );
          },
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
