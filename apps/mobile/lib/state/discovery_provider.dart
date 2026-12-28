import 'package:flutter/foundation.dart';
import 'package:travel_mate/data/api_client.dart';
import 'package:travel_mate/data/location_service.dart';
import 'package:travel_mate/data/models.dart';

enum DiscoveryTab { home, exploreMap }

class DiscoveryProvider extends ChangeNotifier {
  DiscoveryProvider({
    required this.apiClient,
    LocationService? locationService,
  }) : _locationService = locationService ?? const GeolocatorLocationService();

  final TravelMateApiClient apiClient;
  final LocationService _locationService;

  DiscoveryTab _activeTab = DiscoveryTab.home;
  List<CategoryModel> _categories = const [];
  bool _isLoadingCategories = false;
  String? _errorMessage;
  int _nearMeTriggerCount = 0;
  String? _nearMeStatusMessage;

  // Location state (defaults to Kandy manual preset until GPS is requested/selected)
  LocationResult _activeLocation = PilotLocationPresets.kandy;
  bool _isRequestingLocation = false;
  String? _locationNotice;

  // 6 P0 Search Filters
  String _keyword = '';
  double _radiusKm = 10.0;
  double? _maxTravelMinutes;
  TravelMode _travelMode = TravelMode.driving;
  FeeType _feeType = FeeType.both;
  Set<String> _selectedCategorySlugs = <String>{};

  // Search response state
  SearchResponse? _searchResponse;
  bool _isSearching = false;
  String? _searchError;

  DiscoveryTab get activeTab => _activeTab;
  List<CategoryModel> get categories => _categories;
  bool get isLoadingCategories => _isLoadingCategories;
  String? get errorMessage => _errorMessage;
  int get nearMeTriggerCount => _nearMeTriggerCount;
  String? get nearMeStatusMessage => _nearMeStatusMessage;

  LocationResult get activeLocation => _activeLocation;
  bool get isRequestingLocation => _isRequestingLocation;
  String? get locationNotice => _locationNotice;

  String get keyword => _keyword;
  double get radiusKm => _radiusKm;
  double? get maxTravelMinutes => _maxTravelMinutes;
  TravelMode get travelMode => _travelMode;
  FeeType get feeType => _feeType;
  Set<String> get selectedCategorySlugs => Set.unmodifiable(_selectedCategorySlugs);

  SearchResponse? get searchResponse => _searchResponse;
  bool get isSearching => _isSearching;
  String? get searchError => _searchError;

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

  Future<LocationLookupResult> requestCurrentLocation() async {
    _isRequestingLocation = true;
    _locationNotice = null;
    notifyListeners();

    try {
      final result = await _locationService.getCurrentLocation();
      if (result.isGranted && result.location != null) {
        _activeLocation = result.location!;
        _locationNotice = null;
      } else {
        _locationNotice = result.message ??
            'Location permission was denied. Select a pilot district or enter coordinates manually.';
      }
      return result;
    } catch (_) {
      const fallback = LocationLookupResult(
        status: LocationPermissionStatus.denied,
        message:
            'Unable to access GPS right now. Select a pilot district or enter coordinates manually.',
      );
      _locationNotice = fallback.message;
      return fallback;
    } finally {
      _isRequestingLocation = false;
      notifyListeners();
    }
  }

  void selectManualLocation(LocationResult location) {
    _activeLocation = location;
    _locationNotice = null;
    notifyListeners();
  }

  void setKeyword(String value) {
    _keyword = value;
    notifyListeners();
  }

  void updateFilters({
    double? radiusKm,
    double? maxTravelMinutes,
    bool clearMaxTravelMinutes = false,
    TravelMode? travelMode,
    FeeType? feeType,
    Set<String>? selectedCategorySlugs,
  }) {
    if (radiusKm != null) {
      _radiusKm = radiusKm;
    }
    if (clearMaxTravelMinutes) {
      _maxTravelMinutes = null;
    } else if (maxTravelMinutes != null) {
      _maxTravelMinutes = maxTravelMinutes;
    }
    if (travelMode != null) {
      _travelMode = travelMode;
    }
    if (feeType != null) {
      _feeType = feeType;
    }
    if (selectedCategorySlugs != null) {
      _selectedCategorySlugs = Set<String>.from(selectedCategorySlugs);
    }
    notifyListeners();
  }

  void toggleCategory(String slug) {
    final next = Set<String>.from(_selectedCategorySlugs);
    if (next.contains(slug)) {
      next.remove(slug);
    } else {
      next.add(slug);
    }
    _selectedCategorySlugs = next;
    notifyListeners();
  }

  void resetFilters() {
    _keyword = '';
    _radiusKm = 10.0;
    _maxTravelMinutes = null;
    _travelMode = TravelMode.driving;
    _feeType = FeeType.both;
    _selectedCategorySlugs = <String>{};
    notifyListeners();
  }

  SearchRequest buildSearchRequest({int limit = 20, int offset = 0}) {
    return SearchRequest(
      latitude: _activeLocation.latitude,
      longitude: _activeLocation.longitude,
      keyword: _keyword.trim().isEmpty ? null : _keyword.trim(),
      radiusKm: _radiusKm,
      maxTravelMinutes: _maxTravelMinutes,
      travelMode: _travelMode,
      feeType: _feeType,
      categories: _selectedCategorySlugs.isEmpty
          ? null
          : _selectedCategorySlugs.toList(growable: false),
      limit: limit,
      offset: offset,
    );
  }

  Future<void> runSearch() async {
    _isSearching = true;
    _searchError = null;
    notifyListeners();

    try {
      _searchResponse = await apiClient.search(buildSearchRequest());
    } on ApiError catch (err) {
      _searchError = '${err.errorCode}: ${err.message}';
    } catch (_) {
      _searchError = 'Unable to search destinations right now.';
    } finally {
      _isSearching = false;
      notifyListeners();
    }
  }

  /// Reset filters to Explore Near Me defaults (10 km, all categories, both fees,
  /// no max travel time, preserving current travelMode) and fetch GET /api/v1/nearby.
  void applyNearMeDefaults() {
    _keyword = '';
    _radiusKm = 10.0;
    _maxTravelMinutes = null;
    _feeType = FeeType.both;
    _selectedCategorySlugs = <String>{};
    notifyListeners();
  }

  Future<void> runNearMeAtActiveLocation() async {
    applyNearMeDefaults();
    _isSearching = true;
    _searchError = null;
    notifyListeners();

    try {
      _searchResponse = await apiClient.fetchNearby(
        latitude: _activeLocation.latitude,
        longitude: _activeLocation.longitude,
        radiusKm: 10.0,
        travelMode: _travelMode,
      );
      _nearMeStatusMessage =
          'Showing nearby destinations within 10 km of ${_activeLocation.label}.';
    } on ApiError catch (err) {
      _searchError = '${err.errorCode}: ${err.message}';
    } catch (_) {
      _searchError = 'Unable to load nearby destinations right now.';
    } finally {
      _isSearching = false;
      notifyListeners();
    }
  }

  /// Live Explore Near Me flow: attempts GPS first; if granted, fetches /api/v1/nearby.
  /// If denied, returns the lookup result so the UI opens LocationPickerSheet.
  Future<LocationLookupResult> triggerNearMe() async {
    _nearMeTriggerCount += 1;
    applyNearMeDefaults();

    final lookup = await requestCurrentLocation();
    if (lookup.isGranted) {
      await runNearMeAtActiveLocation();
    }
    return lookup;
  }
}
