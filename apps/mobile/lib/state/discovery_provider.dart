import 'package:flutter/foundation.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/data/models.dart';

enum DiscoveryTab { home, exploreMap }

class DiscoveryProvider extends ChangeNotifier {
  DiscoveryProvider({required this.apiClient});

  final TravelMateApiClient apiClient;

  DiscoveryTab _activeTab = DiscoveryTab.home;
  List<CategoryModel> _categories = const [];
  bool _isLoadingCategories = false;
  String? _errorMessage;
  int _nearMeTriggerCount = 0;
  String? _nearMeStatusMessage;

  DiscoveryTab get activeTab => _activeTab;
  List<CategoryModel> get categories => _categories;
  bool get isLoadingCategories => _isLoadingCategories;
  String? get errorMessage => _errorMessage;
  int get nearMeTriggerCount => _nearMeTriggerCount;
  String? get nearMeStatusMessage => _nearMeStatusMessage;

  void setActiveTab(DiscoveryTab tab) {
    if (_activeTab == tab) {
      return;
    }
    _activeTab = tab;
    notifyListeners();
  }

  Future<void> loadCategories() async {
    _isLoadingCategories = true;
    _errorMessage = null;
    notifyListeners();

    try {
      _categories = await apiClient.fetchCategories();
    } on ApiError catch (err) {
      _errorMessage = '${err.errorCode}: ${err.message}';
    } catch (_) {
      _errorMessage = 'Unable to load destination categories.';
    } finally {
      _isLoadingCategories = false;
      notifyListeners();
    }
  }

  /// Placeholder hook for Explore Near Me (wired to GPS + /api/v1/nearby in T-13).
  void triggerNearMe() {
    _nearMeTriggerCount += 1;
    _nearMeStatusMessage = 'Explore Near Me requested (10 km default radius).';
    notifyListeners();
  }
}
