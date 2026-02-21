import { Tabs } from 'expo-router';
import React from 'react';
import { View, StyleSheet, TouchableOpacity, Text } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { IconSymbol } from '@/components/ui/icon-symbol';
import { Fonts } from '@/constants/theme';
import { useTabBar } from '@/contexts/tab-bar-context';

function FloatingTabBar({ state, descriptors, navigation }: any) {
  const insets = useSafeAreaInsets();
  const { tabBarVisible } = useTabBar();

  const icons: Record<string, { name: any; label: string }> = {
    index: { name: 'magnifyingglass', label: 'Search' },
    results: { name: 'list.bullet', label: 'Results' },
    explore: { name: 'person.2.fill', label: 'Friends' },
    groups: { name: 'person.3.fill', label: 'Groups' },
    profile: { name: 'person.crop.circle', label: 'Profile' },
  };

  if (!tabBarVisible) return null;

  return (
    <View style={[styles.floatingBarWrapper, { paddingBottom: Math.max(insets.bottom, 12) }]}>
      <View style={styles.floatingBar}>
        {state.routes.map((route: any, index: number) => {
          const isFocused = state.index === index;
          const icon = icons[route.name] || { name: 'questionmark', label: route.name };

          const onPress = () => {
            const event = navigation.emit({
              type: 'tabPress',
              target: route.key,
              canPreventDefault: true,
            });
            if (!isFocused && !event.defaultPrevented) {
              navigation.navigate(route.name);
            }
          };

          return (
            <TouchableOpacity
              key={route.key}
              onPress={onPress}
              activeOpacity={0.7}
              style={styles.tabItem}
            >
              <IconSymbol
                name={icon.name}
                size={22}
                color={isFocused ? '#2D2D2D' : '#BBBBBB'}
              />
              <Text
                style={[
                  styles.tabLabel,
                  { color: isFocused ? '#2D2D2D' : '#BBBBBB' },
                ]}
              >
                {icon.label}
              </Text>
            </TouchableOpacity>
          );
        })}
      </View>
    </View>
  );
}

export default function TabLayout() {
  return (
    <Tabs
      tabBar={(props) => <FloatingTabBar {...props} />}
      screenOptions={{
        headerShown: false,
      }}
    >
      <Tabs.Screen name="index" />
      <Tabs.Screen name="results" />
      <Tabs.Screen name="explore" />
      <Tabs.Screen name="groups" />
      <Tabs.Screen name="profile" />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  floatingBarWrapper: {
    position: 'absolute',
    bottom: 0,
    left: 0,
    right: 0,
    alignItems: 'center',
    pointerEvents: 'box-none',
  },
  floatingBar: {
    flexDirection: 'row',
    backgroundColor: '#FFFFFF',
    borderRadius: 32,
    paddingHorizontal: 20,
    paddingVertical: 12,
    gap: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.10,
    shadowRadius: 14,
    elevation: 10,
    borderWidth: 1,
    borderColor: '#EBEBEB',
  },
  tabItem: {
    alignItems: 'center',
    gap: 2,
    minWidth: 44,
  },
  tabLabel: {
    fontSize: 10,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
  },
});
