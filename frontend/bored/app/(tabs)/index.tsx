import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  StyleSheet,
  TextInput,
  View,
  Text,
  TouchableOpacity,
  Pressable,
  ScrollView,
  Dimensions,
  Keyboard,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useRouter } from 'expo-router';
import * as Haptics from 'expo-haptics';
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
  interpolateColor,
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
  { label: 'Music', value: 'music' },
  { label: 'Art', value: 'art' },
  { label: 'Food', value: 'food' },
  { label: 'Outdoors', value: 'outdoors' },
  { label: 'Fitness', value: 'fitness' },
];

const DISTANCE_OPTIONS = ['1 mi', '5 mi', '10 mi', '25 mi', '50 mi'];

const { width: screenWidth, height: screenHeight } = Dimensions.get('window');

const CHARGE_DURATION = 2000; // 2 seconds hold

export default function HomeScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { setTabBarVisible } = useTabBar();
  const { setResults, setSearchTags, isLoading, setIsLoading } = useResults();
  const [text, setText] = useState('');
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [selectedDistance, setSelectedDistance] = useState('10 mi');
  const [phase, setPhase] = useState<'idle' | 'charging' | 'expanding' | 'loading'>('idle');

  // Button position & size tracking
  const [buttonCenter, setButtonCenter] = useState({ x: screenWidth / 2, y: screenHeight / 2 });
  const [buttonSize, setButtonSize] = useState({ width: 0, height: 0 });
  const buttonRef = useRef<View>(null);

  // Animation values
  const expandProgress = useSharedValue(0);
  const loadingOpacity = useSharedValue(0);
  const chargeProgress = useSharedValue(0); // 0 → 1 over 2s
  const rgbBacklightPhase = useSharedValue(0);

  // Haptic refs
  const chargeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const hapticIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const phaseRef = useRef(phase);
  phaseRef.current = phase;

  const toggleTag = (value: string) => {
    setSelectedTags((prev) =>
      prev.includes(value) ? prev.filter((t) => t !== value) : [...prev, value]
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
      // Query for plan/results
      const planRes = await fetch(`${Config.API_BASE}/plan`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: Config.USER_ID,
          k: 10,
          text: text || undefined,
          tags: selectedTags.length > 0 ? selectedTags : undefined,
        }),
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
  }, [text, selectedTags, setResults, setIsLoading]);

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

  // RGB backlight cycle for "TV lights" effect behind the button
  useEffect(() => {
    rgbBacklightPhase.value = 0;
    rgbBacklightPhase.value = withRepeat(
      withTiming(1, { duration: 9000, easing: Easing.linear }),
      -1,
      false
    );
  }, [rgbBacklightPhase]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopHaptics();
      if (chargeTimerRef.current) clearTimeout(chargeTimerRef.current);
    };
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

  const rgbBacklightStyle = useAnimatedStyle(() => {
    const glowColor = interpolateColor(
      rgbBacklightPhase.value,
      [0, 0.2, 0.4, 0.6, 0.8, 1],
      ['#FF4D6D', '#FF9A3D', '#63F58F', '#4DD7FF', '#A172FF', '#FF4D6D']
    );

    return {
      backgroundColor: glowColor,
      shadowColor: glowColor,
      shadowOpacity: 0.55,
      shadowRadius: 26,
      shadowOffset: { width: 0, height: 0 },
      opacity: 0.34,
    };
  });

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
                  const isSelected = selectedTags.includes(tag.value);
                  return (
                    <TouchableOpacity
                      key={tag.value}
                      style={[styles.tag, isSelected && styles.tagSelected]}
                      onPress={() => toggleTag(tag.value)}
                      activeOpacity={0.7}
                    >
                      <Text style={[styles.tagText, isSelected && styles.tagTextSelected]}>
                        {tag.label}
                      </Text>
                    </TouchableOpacity>
                  );
                })}
              </View>
            </View>

            {/* Distance Selector */}
            <View style={styles.distanceSection}>
              <Text style={styles.sectionLabel}>Distance</Text>
              <View style={styles.distanceRow}>
                {DISTANCE_OPTIONS.map((dist) => {
                  const isSelected = selectedDistance === dist;
                  return (
                    <TouchableOpacity
                      key={dist}
                      style={[styles.distanceChip, isSelected && styles.distanceChipSelected]}
                      onPress={() => setSelectedDistance(dist)}
                      activeOpacity={0.7}
                    >
                      <Text
                        style={[
                          styles.distanceText,
                          isSelected && styles.distanceTextSelected,
                        ]}
                      >
                        {dist}
                      </Text>
                    </TouchableOpacity>
                  );
                })}
              </View>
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
          <Animated.View pointerEvents="none" style={[styles.boredButtonBacklight, rgbBacklightStyle]} />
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
  distanceRow: {
    flexDirection: 'row',
    gap: 8,
  },
  distanceChip: {
    flex: 1,
    backgroundColor: '#F3F3F3',
    borderRadius: 14,
    paddingVertical: 10,
    alignItems: 'center',
    borderWidth: 1.5,
    borderColor: '#E8E8E8',
  },
  distanceChipSelected: {
    backgroundColor: '#2D2D2D',
    borderColor: '#2D2D2D',
  },
  distanceText: {
    fontSize: 13,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
    color: '#555',
  },
  distanceTextSelected: {
    color: '#FFF',
  },
  boredButtonWrapper: {
    alignSelf: 'center',
    marginTop: 0,
    alignItems: 'center',
    justifyContent: 'center',
    width: 240,
    height: 170,
  },
  boredButtonBacklight: {
    position: 'absolute',
    width: 210,
    height: 86,
    borderRadius: 43,
    zIndex: 0,
    elevation: 10,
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
