import React, { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import {
  StyleSheet,
  TextInput,
  View,
  Text,
  TouchableOpacity,
  Pressable,
  ScrollView,
  FlatList,
  Modal,
  Dimensions,
  Keyboard,
  Switch,
} from 'react-native';
import Slider from '@react-native-community/slider';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import * as Haptics from 'expo-haptics';
import * as Location from 'expo-location';
import Animated, {
  useSharedValue,
  useAnimatedStyle,
  withRepeat,
  withTiming,
  withDelay,
  withSequence,
  Easing,
  runOnJS,
  interpolate,
  cancelAnimation,
  useAnimatedProps,
  type SharedValue,
} from 'react-native-reanimated';
import Svg, { Rect } from 'react-native-svg';
import { Fonts } from '@/constants/theme';
import { Config } from '@/constants/config';
import { useTabBar } from '@/contexts/tab-bar-context';
import { useResults } from '@/contexts/results-context';

const AnimatedRect = Animated.createAnimatedComponent(Rect);

const RECOMMENDED_TAGS = [
  'Music Venue',
  'Arts and Entertainment',
  'Restaurant',
  'Sports and Recreation',
  'Gym',
  'Comedy Club',
  'Night Club',
  'Farmers Market',
  'Theater',
  'Jazz and Blues Venue',
];

const ALL_CATEGORIES = [
  'Adult Education', 'Agriculture and Forestry Service', 'Airport Service',
  'Alternative Medicine Clinic', 'Arcade', 'Art Gallery', 'Art Museum',
  'Art School', 'Art Studio', 'Arts and Entertainment', 'Bar', 'Barbershop',
  'Baseball', 'Baseball Field', 'Baseball Stadium', 'Basketball',
  'Basketball Stadium', 'Beer Festival', 'Bingo Center', 'Boxing Gym',
  'Brewery', 'Business Service', 'Business and Professional Services',
  'Career Counselor', 'Church', 'College Baseball Diamond', 'Comedy Club',
  'Community Center', 'Community and Government', 'Concert Hall', 'Conference',
  'Convention', 'Creative Service', 'Culinary School', 'Cultural Center',
  'Dance Studio', 'Dining and Drinking', 'Education', 'Employment Agency',
  'Entertainment Event', 'Event', 'Exhibit', 'Fair', 'Farmers Market',
  'Fashion Retail', 'Festival', 'Financial Service', 'Food Stand',
  'Food and Beverage Service', 'Furniture and Home Store', 'Gaming Cafe',
  'General Entertainment', 'Golf Club', 'Government Building', 'Gym',
  'Hair Salon', 'Health and Medicine', 'Healthcare Clinic', 'History Museum',
  'Jazz and Blues Venue', 'Karaoke Bar', 'Karaoke Box', 'Law Office',
  'Legal Service', 'Lounge', 'Management Consultant', 'Marketplace',
  'Medical Center', 'Medical Lab', 'Movie Theater', 'Music Venue',
  'Night Club', 'Organization', 'Other Event', 'Other Nightlife',
  'Party Center', 'Performing Arts Venue', 'Pilates Studio', 'Pop-Up Store',
  'Primary and Secondary School', 'Pub', 'Public and Social Service',
  'Real Estate Agency', 'Real Estate Service', 'Repair Service', 'Restaurant',
  'Rock Club', 'Rooftop Bar', 'Running Club', 'Salsa Club', 'Skin Care Clinic',
  'Soccer Club', 'Social Club', 'Social Services Organization',
  'Spiritual Center', 'Sporting Event', 'Sports Club', 'Sports and Recreation',
  'Stadium', 'Street Fair', 'Street Food Gathering', 'Technology Business',
  'Theater', 'Trade Fair', 'Trade School', 'University', 'Volleyball Court',
  'Warehouse or Wholesale Store', 'Whisky Bar', 'Writing', 'Yoga Studio',
];

const { width: screenWidth, height: screenHeight } = Dimensions.get('window');

const CHARGE_DURATION = 2000; // 2 seconds hold

export default function HomeScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { setTabBarVisible } = useTabBar();
  const { setResults, setSearchTags, isLoading, setIsLoading } = useResults();
  const [text, setText] = useState('');
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [selectedDistance, setSelectedDistance] = useState(10);
  const [useLocationFilter, setUseLocationFilter] = useState(false);
  const [phase, setPhase] = useState<'idle' | 'charging' | 'expanding' | 'loading'>('idle');
  const [userLocation, setUserLocation] = useState<{ lat: number; lng: number } | null>(null);

  // Category search state
  const [tagSearch, setTagSearch] = useState('');
  const [showTagPicker, setShowTagPicker] = useState(false);

  // Button position & size tracking
  const [buttonCenter, setButtonCenter] = useState({ x: screenWidth / 2, y: screenHeight / 2 });
  const [buttonSize, setButtonSize] = useState({ width: 0, height: 0 });
  const buttonRef = useRef<View>(null);

  // Animation values
  const expandProgress = useSharedValue(0);
  const loadingOpacity = useSharedValue(0);
  const chargeProgress = useSharedValue(0); // 0 → 1 over 2s

  // Haptic refs
  const chargeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const hapticIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const phaseRef = useRef(phase);
  phaseRef.current = phase;

  // Filtered categories for the search picker
  const filteredCategories = useMemo(() => {
    if (!tagSearch.trim()) return ALL_CATEGORIES;
    const q = tagSearch.toLowerCase();
    return ALL_CATEGORIES.filter((c) => c.toLowerCase().includes(q));
  }, [tagSearch]);

  const toggleTag = (tag: string) => {
    setSelectedTags((prev) =>
      prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]
    );
  };

  const measureButton = useCallback(() => {
    if (buttonRef.current) {
      buttonRef.current.measureInWindow((x, y, w, h) => {
        setButtonCenter({ x: x + w / 2, y: y + h / 2 });
      });
    }
  }, []);

  const stopHaptics = useCallback(() => {
    if (hapticIntervalRef.current) {
      clearInterval(hapticIntervalRef.current);
      hapticIntervalRef.current = null;
    }
  }, []);

  const startHaptics = useCallback(() => {
    stopHaptics();
    let elapsed = 0;
    const tick = () => {
      if (phaseRef.current !== 'charging') return;
      Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
      elapsed += 50;
      // Accelerate: start at 300ms intervals, end at 40ms
      const progress = Math.min(elapsed / CHARGE_DURATION, 1);
      const interval = Math.max(300 - progress * 260, 40);
      hapticIntervalRef.current = setTimeout(tick, interval);
    };
    hapticIntervalRef.current = setTimeout(tick, 300);
  }, []);

  const submitAndFetchResults = useCallback(async () => {
    setIsLoading(true);
    try {
      // Only include location params if we have user location
      const requestBody: any = {
        user_id: Config.USER_ID,
        k: 20,
        text: text || undefined,
        tags: selectedTags.length > 0 ? selectedTags : undefined,
      };

      if (useLocationFilter && userLocation) {
        console.log('Using location:', userLocation);
        const radiusKm = selectedDistance * 1.60934;
        requestBody.lat = userLocation.lat;
        requestBody.lng = userLocation.lng;
        requestBody.radius_km = radiusKm;
      } else if (useLocationFilter && !userLocation) {
        console.log('Location filter enabled but location not available');
      } else {
        console.log('Location filter disabled, searching without location filter');
      }

      // Query for plan/results
      const planRes = await fetch(`${Config.API_BASE}/plan`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requestBody),
      });
      if (!planRes.ok) {
        console.error('Plan API error:', planRes.status, await planRes.text());
        setResults([]);
        return;
      }
      const planData = await planRes.json();
      console.log('Plan results count:', planData.results?.length ?? 0);
      setSearchTags(planData.search_tags || []);
      setResults(planData.results || []);
    } catch (err) {
      console.error('API error:', err);
      setResults([]);
    } finally {
      setIsLoading(false);
    }
  }, [text, selectedTags, selectedDistance, useLocationFilter, userLocation, setResults, setIsLoading, setSearchTags]);

  // Track the API promise so we can wait for it in showLoading
  const apiPromiseRef = useRef<Promise<void> | null>(null);

  const showLoading = useCallback(() => {
    setPhase('loading');
    loadingOpacity.value = withTiming(1, { duration: 300 });

    // Wait for BOTH: minimum 1.5s display AND API completion
    const minDelay = new Promise<void>((r) => setTimeout(r, 1500));
    const apiDone = apiPromiseRef.current ?? Promise.resolve();

    Promise.all([minDelay, apiDone]).then(() => {
      loadingOpacity.value = withTiming(0, { duration: 300 });
      setTimeout(() => {
        expandProgress.value = 0;
        chargeProgress.value = 0;
        setPhase('idle');
        setTabBarVisible(true);
        router.navigate('/(tabs)/results');
      }, 300);
    });
  }, [router, setTabBarVisible]);

  const triggerExpand = useCallback(() => {
    stopHaptics();
    Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
    setTabBarVisible(false);
    setPhase('expanding');
    // Fire API calls immediately while expand animation plays
    apiPromiseRef.current = submitAndFetchResults();
    expandProgress.value = withTiming(1, { duration: 600, easing: Easing.out(Easing.cubic) }, () => {
      runOnJS(showLoading)();
    });
  }, [showLoading, setTabBarVisible, submitAndFetchResults]);

  const handlePressIn = useCallback(() => {
    if (phaseRef.current !== 'idle') return;
    measureButton();
    setPhase('charging');
    // Animate charge progress 0→1 over 2s
    chargeProgress.value = 0;
    chargeProgress.value = withTiming(1, { duration: CHARGE_DURATION, easing: Easing.out(Easing.quad) });
    // Start haptics
    startHaptics();
    // After 2s, trigger expand
    chargeTimerRef.current = setTimeout(() => {
      triggerExpand();
    }, CHARGE_DURATION);
  }, [measureButton, startHaptics, triggerExpand]);

  const handlePressOut = useCallback(() => {
    if (phaseRef.current !== 'charging') return;
    // Cancelled early
    if (chargeTimerRef.current) {
      clearTimeout(chargeTimerRef.current);
      chargeTimerRef.current = null;
    }
    stopHaptics();
    cancelAnimation(chargeProgress);
    chargeProgress.value = withTiming(0, { duration: 200 });
    setPhase('idle');
  }, [stopHaptics]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopHaptics();
      if (chargeTimerRef.current) clearTimeout(chargeTimerRef.current);
    };
  }, []);

  // Request location permission and get location on mount
  useEffect(() => {
    (async () => {
      try {
        console.log('Requesting location permission...');
        const { status } = await Location.requestForegroundPermissionsAsync();
        console.log('Location permission status:', status);
        if (status !== 'granted') {
          console.warn('Location permission denied');
          return;
        }
        console.log('Getting current position...');
        const location = await Location.getCurrentPositionAsync({
          accuracy: Location.Accuracy.Balanced,
        });
        console.log('Location obtained:', location.coords.latitude, location.coords.longitude);
        setUserLocation({
          lat: location.coords.latitude,
          lng: location.coords.longitude,
        });
      } catch (error) {
        console.error('Error getting location:', error);
      }
    })();
  }, []);

  // Expanding overlay style — positioned at button center
  const expandingStyle = useAnimatedStyle(() => {
    const scale = interpolate(expandProgress.value, [0, 1], [1, 30]);
    return {
      transform: [{ scale }],
    };
  });

  // Loading text animation
  const loadingStyle = useAnimatedStyle(() => ({
    opacity: loadingOpacity.value,
  }));

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      {/* Header */}
      <View style={styles.header}>
        <Text style={styles.headerText}>Bored</Text>
      </View>

      {/* Thought Bubble Content */}
      <ScrollView
        style={styles.scrollArea}
        contentContainerStyle={styles.scrollContent}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.bubbleContainer}>
          {/* Main bubble */}
          <View style={styles.bubble}>
            {/* Text Input */}
            <View style={styles.inputSection}>
              <Text style={styles.sectionLabel}>What to do...</Text>
              <TextInput
                style={styles.textInput}
                value={text}
                onChangeText={setText}
                placeholder="I feel like doing something fun..."
                placeholderTextColor="#999"
                multiline
                submitBehavior="blurAndSubmit"
                returnKeyType="done"
                onSubmitEditing={Keyboard.dismiss}
                textAlignVertical="top"
              />
            </View>

            {/* Recommended Tags */}
            <View style={styles.tagsSection}>
              <Text style={styles.sectionLabel}>Recommended tags</Text>
              <View style={styles.tagsWrap}>
                {RECOMMENDED_TAGS.map((tag) => {
                  const isSelected = selectedTags.includes(tag);
                  return (
                    <TouchableOpacity
                      key={tag}
                      style={[styles.tag, isSelected && styles.tagSelected]}
                      onPress={() => toggleTag(tag)}
                      activeOpacity={0.7}
                    >
                      <Text style={[styles.tagText, isSelected && styles.tagTextSelected]}>
                        {tag}
                      </Text>
                    </TouchableOpacity>
                  );
                })}
              </View>
            </View>

            {/* Browse All Tags */}
            <View style={styles.tagsSection}>
              <TouchableOpacity
                style={styles.browseTagsButton}
                onPress={() => setShowTagPicker(true)}
                activeOpacity={0.7}
              >
                <Text style={styles.browseTagsText}>+ Browse all tags</Text>
              </TouchableOpacity>
              {/* Show extra selected tags not in recommended list */}
              {selectedTags.filter((t) => !RECOMMENDED_TAGS.includes(t)).length > 0 && (
                <View style={[styles.tagsWrap, { marginTop: 8 }]}>
                  {selectedTags
                    .filter((t) => !RECOMMENDED_TAGS.includes(t))
                    .map((tag) => (
                      <TouchableOpacity
                        key={tag}
                        style={[styles.tag, styles.tagSelected]}
                        onPress={() => toggleTag(tag)}
                        activeOpacity={0.7}
                      >
                        <Text style={[styles.tagText, styles.tagTextSelected]}>
                          {tag} ✕
                        </Text>
                      </TouchableOpacity>
                    ))}
                </View>
              )}
            </View>

            {/* Distance Selector */}
            <View style={styles.distanceSection}>
              <View style={styles.distanceHeader}>
                <Text style={styles.sectionLabel}>Distance Filter</Text>
                <Switch
                  value={useLocationFilter}
                  onValueChange={setUseLocationFilter}
                  trackColor={{ false: '#E8E8E8', true: '#2D2D2D' }}
                  thumbColor="#FFFFFF"
                />
              </View>
              {useLocationFilter && (
                <View style={styles.sliderContainer}>
                  <View style={styles.sliderLabels}>
                    <Text style={styles.sliderLabel}>1 mi</Text>
                    <Text style={styles.sliderLabel}>50 mi</Text>
                  </View>
                  <Slider
                    style={styles.slider}
                    minimumValue={1}
                    maximumValue={50}
                    step={1}
                    value={selectedDistance}
                    onValueChange={setSelectedDistance}
                    minimumTrackTintColor="#2D2D2D"
                    maximumTrackTintColor="#E8E8E8"
                    thumbTintColor="#2D2D2D"
                  />
                  <Text style={styles.sliderValue}>{selectedDistance} mi</Text>
                </View>
              )}
            </View>
          </View>
        </View>

        {/* Thought-bubble tail */}
        <View style={styles.bubbleThoughtTail} pointerEvents="none">
          <View style={[styles.bubbleThoughtDot, styles.bubbleThoughtDotLarge]} />
          <View style={[styles.bubbleThoughtDot, styles.bubbleThoughtDotMedium]} />
          <View style={[styles.bubbleThoughtDot, styles.bubbleThoughtDotSmall]} />
          <View style={[styles.bubbleThoughtDot, styles.bubbleThoughtDotTiny]} />
        </View>

        {/* I'm Bored Button */}
        <View ref={buttonRef} style={styles.boredButtonWrapper} onLayout={measureButton}>
          <CircularProgressRing chargeProgress={chargeProgress} buttonWidth={buttonSize.width} buttonHeight={buttonSize.height} />
          <Pressable
            onPressIn={handlePressIn}
            onPressOut={handlePressOut}
            disabled={phase !== 'idle' && phase !== 'charging'}
          >
            <Animated.View
              style={styles.boredButton}
              onLayout={(e) => {
                const { width, height } = e.nativeEvent.layout;
                setButtonSize({ width, height });
              }}
            >
              <Text style={styles.boredButtonText}>I'm Bored</Text>
            </Animated.View>
          </Pressable>
        </View>
      </ScrollView>

      {/* Expanding overlay — centered on button */}
      {(phase === 'expanding' || phase === 'loading') && (
        <View style={styles.expandOverlayContainer} pointerEvents="auto">
          <Animated.View
            style={[
              styles.expandCircle,
              { left: buttonCenter.x - 30, top: buttonCenter.y - 30 },
              expandingStyle,
            ]}
          />
          {phase === 'loading' && (
            <Animated.View style={[styles.loadingContainer, loadingStyle]}>
              <Text style={styles.loadingText}>Finding things to do...</Text>
              <LoadingDots />
            </Animated.View>
          )}
        </View>
      )}

      {/* Tag Picker Modal */}
      <Modal
        visible={showTagPicker}
        animationType="slide"
        transparent
        onRequestClose={() => setShowTagPicker(false)}
      >
        <Pressable style={styles.modalOverlay} onPress={() => setShowTagPicker(false)}>
          <Pressable style={styles.modalSheet} onPress={() => {}}>
            <View style={styles.modalHeader}>
              <Text style={styles.modalTitle}>Browse Tags</Text>
              <TouchableOpacity onPress={() => setShowTagPicker(false)}>
                <Text style={styles.modalDone}>Done</Text>
              </TouchableOpacity>
            </View>
            <TextInput
              style={styles.modalSearchBox}
              placeholder="Search categories..."
              placeholderTextColor="#999"
              value={tagSearch}
              onChangeText={setTagSearch}
              autoCorrect={false}
              clearButtonMode="while-editing"
            />
            <FlatList
              data={filteredCategories}
              keyExtractor={(item) => item}
              keyboardShouldPersistTaps="handled"
              renderItem={({ item }) => {
                const isSelected = selectedTags.includes(item);
                return (
                  <TouchableOpacity
                    style={styles.categoryRow}
                    onPress={() => toggleTag(item)}
                    activeOpacity={0.7}
                  >
                    <Text style={styles.categoryText}>{item}</Text>
                    {isSelected && <Text style={styles.categoryCheck}>✓</Text>}
                  </TouchableOpacity>
                );
              }}
              ListEmptyComponent={
                <Text style={styles.emptyText}>No matching categories</Text>
              }
            />
          </Pressable>
        </Pressable>
      </Modal>
    </View>
  );
}

function LoadingDots() {
  const dot1 = useSharedValue(0);
  const dot2 = useSharedValue(0);
  const dot3 = useSharedValue(0);

  useEffect(() => {
    dot1.value = withRepeat(
      withSequence(
        withTiming(-8, { duration: 400, easing: Easing.inOut(Easing.ease) }),
        withTiming(0, { duration: 400, easing: Easing.inOut(Easing.ease) })
      ),
      -1
    );
    dot2.value = withDelay(
      150,
      withRepeat(
        withSequence(
          withTiming(-8, { duration: 400, easing: Easing.inOut(Easing.ease) }),
          withTiming(0, { duration: 400, easing: Easing.inOut(Easing.ease) })
        ),
        -1
      )
    );
    dot3.value = withDelay(
      300,
      withRepeat(
        withSequence(
          withTiming(-8, { duration: 400, easing: Easing.inOut(Easing.ease) }),
          withTiming(0, { duration: 400, easing: Easing.inOut(Easing.ease) })
        ),
        -1
      )
    );
  }, []);

  const d1 = useAnimatedStyle(() => ({ transform: [{ translateY: dot1.value }] }));
  const d2 = useAnimatedStyle(() => ({ transform: [{ translateY: dot2.value }] }));
  const d3 = useAnimatedStyle(() => ({ transform: [{ translateY: dot3.value }] }));

  return (
    <View style={styles.dotsRow}>
      <Animated.View style={[styles.dot, d1]} />
      <Animated.View style={[styles.dot, d2]} />
      <Animated.View style={[styles.dot, d3]} />
    </View>
  );
}

function CircularProgressRing({ chargeProgress, buttonWidth, buttonHeight }: {
  chargeProgress: SharedValue<number>;
  buttonWidth: number;
  buttonHeight: number;
}) {
  // Avoid conditional return null — React 19 + Reanimated triggers
  // "Expected static flag was missing" when the component tree changes shape.
  const ready = buttonWidth > 0 && buttonHeight > 0;
  const safeWidth = ready ? buttonWidth : 100;
  const safeHeight = ready ? buttonHeight : 44;

  const GAP = 4; // small gap between button edge and ring
  const BTN_RADIUS = 30;
  const RING_WIDTH = safeWidth + GAP * 2;
  const RING_HEIGHT = safeHeight + GAP * 2;
  const RING_RADIUS = BTN_RADIUS + GAP;
  const STROKE_WIDTH = 3;
  // Perimeter of rounded rect: 2*(w-2r) + 2*(h-2r) + 2*π*r
  const PERIMETER =
    2 * (RING_WIDTH - 2 * RING_RADIUS) +
    2 * (RING_HEIGHT - 2 * RING_RADIUS) +
    2 * Math.PI * RING_RADIUS;

  const animatedProps = useAnimatedProps(() => ({
    strokeDashoffset: PERIMETER * (1 - chargeProgress.value),
  }));

  const opacityStyle = useAnimatedStyle(() => ({
    opacity: ready
      ? interpolate(chargeProgress.value, [0, 0.02, 1], [0, 1, 1])
      : 0,
  }));

  const halfStroke = STROKE_WIDTH / 2;
  const svgW = RING_WIDTH + STROKE_WIDTH;
  const svgH = RING_HEIGHT + STROKE_WIDTH;

  return (
    <Animated.View
      style={[
        {
          position: 'absolute',
          width: svgW,
          height: svgH,
        },
        opacityStyle,
      ]}
    >
      <Svg width={svgW} height={svgH}>
        {/* Background track */}
        <Rect
          x={halfStroke}
          y={halfStroke}
          width={RING_WIDTH}
          height={RING_HEIGHT}
          rx={RING_RADIUS}
          ry={RING_RADIUS}
          stroke="#E8E8E8"
          strokeWidth={STROKE_WIDTH}
          fill="none"
          opacity={0.5}
        />
        {/* Animated progress border */}
        <AnimatedRect
          x={halfStroke}
          y={halfStroke}
          width={RING_WIDTH}
          height={RING_HEIGHT}
          rx={RING_RADIUS}
          ry={RING_RADIUS}
          stroke="#2D2D2D"
          strokeWidth={STROKE_WIDTH}
          fill="none"
          strokeLinecap="round"
          strokeDasharray={PERIMETER}
          animatedProps={animatedProps}
        />
      </Svg>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#F5F0EB',
  },
  header: {
    paddingHorizontal: 24,
    paddingTop: 12,
    paddingBottom: 8,
  },
  headerText: {
    fontSize: 34,
    fontWeight: '800',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    letterSpacing: -0.5,
  },
  scrollArea: {
    flex: 1,
  },
  scrollContent: {
    paddingHorizontal: 20,
    paddingBottom: 120,
  },
  bubbleContainer: {
    alignItems: 'center',
  },
  bubble: {
    backgroundColor: '#FFFFFF',
    borderRadius: 28,
    padding: 20,
    width: '100%',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.08,
    shadowRadius: 12,
    elevation: 4,
  },
  bubbleThoughtTail: {
    alignSelf: 'center',
    alignItems: 'center',
    justifyContent: 'space-between',
    width: 40,
    height: 88,
    marginTop: 15,
    marginBottom: 0,
    zIndex: 2,
  },
  bubbleThoughtDot: {
    backgroundColor: '#FFFFFF',
    borderWidth: 1.5,
    borderColor: '#E8E0D7',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.05,
    shadowRadius: 8,
    elevation: 2,
    marginBottom: 10,
  },
  bubbleThoughtDotLarge: {
    width: 34,
    height: 34,
    borderRadius: 17,
  },
  bubbleThoughtDotMedium: {
    width: 26,
    height: 26,
    borderRadius: 13,
  },
  bubbleThoughtDotSmall: {
    width: 20,
    height: 20,
    borderRadius: 10,
  },
  bubbleThoughtDotTiny: {
    width: 14,
    height: 14,
    borderRadius: 7,
  },
  inputSection: {
    marginBottom: 20,
  },
  sectionLabel: {
    fontSize: 14,
    fontWeight: '600',
    color: '#888',
    marginBottom: 8,
    fontFamily: Fonts.rounded,
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  textInput: {
    backgroundColor: '#F8F8F8',
    borderRadius: 16,
    paddingHorizontal: 16,
    paddingTop: 14,
    paddingBottom: 14,
    fontSize: 16,
    fontFamily: Fonts.sans,
    color: '#2D2D2D',
    minHeight: 48,
    maxHeight: 200,
    borderWidth: 1.5,
    borderColor: '#EBEBEB',
  },
  tagsSection: {
    marginBottom: 20,
  },
  tagsWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  tag: {
    backgroundColor: '#F3F3F3',
    borderRadius: 20,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderWidth: 1.5,
    borderColor: '#E8E8E8',
  },
  tagSelected: {
    backgroundColor: '#2D2D2D',
    borderColor: '#2D2D2D',
  },
  tagText: {
    fontSize: 14,
    fontFamily: Fonts.rounded,
    color: '#555',
    fontWeight: '500',
  },
  tagTextSelected: {
    color: '#FFF',
  },
  distanceSection: {
    marginBottom: 4,
  },
  distanceHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  sliderContainer: {
    paddingTop: 8,
  },
  sliderLabels: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: 4,
    marginBottom: 8,
  },
  sliderLabel: {
    fontSize: 12,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#888',
  },
  slider: {
    width: '100%',
    height: 40,
  },
  sliderValue: {
    fontSize: 14,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    textAlign: 'center',
    marginTop: 4,
  },
  browseTagsButton: {
    backgroundColor: '#F3F3F3',
    borderRadius: 20,
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderWidth: 1.5,
    borderColor: '#E8E8E8',
    alignSelf: 'flex-start',
    marginBottom: 8,
  },
  browseTagsText: {
    fontSize: 14,
    fontFamily: Fonts.rounded,
    color: '#888',
    fontWeight: '600',
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.5)',
    justifyContent: 'flex-end',
  },
  modalSheet: {
    backgroundColor: '#FFF',
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    maxHeight: '70%',
    paddingBottom: 34,
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingTop: 16,
    paddingBottom: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#F0F0F0',
  },
  modalTitle: {
    fontSize: 18,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  modalDone: {
    fontSize: 16,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#007AFF',
  },
  modalSearchBox: {
    marginHorizontal: 16,
    marginVertical: 10,
    backgroundColor: '#F3F3F3',
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 10,
    fontSize: 15,
    fontFamily: Fonts.sans,
    color: '#2D2D2D',
    borderWidth: 1,
    borderColor: '#E8E8E8',
  },
  categoryRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 13,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: '#F0F0F0',
  },
  categoryText: {
    fontSize: 15,
    fontFamily: Fonts.sans,
    color: '#2D2D2D',
  },
  categoryCheck: {
    fontSize: 18,
    color: '#007AFF',
    fontWeight: '600',
  },
  emptyText: {
    textAlign: 'center',
    color: '#999',
    fontSize: 14,
    fontFamily: Fonts.sans,
    paddingVertical: 30,
  },
  boredButtonWrapper: {
    alignSelf: 'center',
    marginTop: 0,
    alignItems: 'center',
    justifyContent: 'center',
    width: 240,
    height: 170,
  },
  boredButton: {
    backgroundColor: '#FFFFFF',
    borderRadius: 30,
    paddingVertical: 18,
    paddingHorizontal: 40,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.10,
    shadowRadius: 12,
    elevation: 6,
    borderWidth: 1.5,
    borderColor: '#E8E8E8',
  },
  boredButtonText: {
    color: '#2D2D2D',
    fontSize: 22,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    letterSpacing: 0.5,
  },
  // Expanding overlay
  expandOverlayContainer: {
    ...StyleSheet.absoluteFillObject,
    zIndex: 100,
  },
  expandCircle: {
    position: 'absolute',
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: '#FFFFFF',
  },
  loadingContainer: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    alignItems: 'center',
    justifyContent: 'center',
  },
  loadingText: {
    fontSize: 20,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    marginBottom: 16,
  },
  dotsRow: {
    flexDirection: 'row',
    gap: 8,
  },
  dot: {
    width: 10,
    height: 10,
    borderRadius: 5,
    backgroundColor: '#2D2D2D',
  },
});
