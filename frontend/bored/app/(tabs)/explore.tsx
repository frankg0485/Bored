import React, { useState, useMemo } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  ScrollView,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Fonts } from '@/constants/theme';

type User = {
  id: string;
  displayName: string;
  handle: string;
  vibes: string[];
};

const MOCK_USERS: User[] = [
  { id: '1', displayName: 'Maya Chen', handle: 'maya_chen', vibes: ['Outdoors', 'Yoga', 'Coffee'] },
  { id: '2', displayName: 'Jordan Park', handle: 'jordanpark', vibes: ['Music', 'Nightlife', 'Food'] },
  { id: '3', displayName: 'Alex Rivera', handle: 'alexrivera', vibes: ['Art', 'Culture', 'Travel'] },
  { id: '4', displayName: 'Sam Torres', handle: 'sam_torres', vibes: ['Hiking', 'Wellness', 'Outdoors'] },
  { id: '5', displayName: 'Priya Nair', handle: 'priya.nair', vibes: ['Food', 'Cooking', 'Social'] },
  { id: '6', displayName: 'Chris Lee', handle: 'chrislee', vibes: ['Gaming', 'Tech', 'Fun'] },
  { id: '7', displayName: 'Dana Kim', handle: 'danakim', vibes: ['Jazz', 'Books', 'Chill'] },
  { id: '8', displayName: 'Morgan Webb', handle: 'morganwebb', vibes: ['Sports', 'Active', 'Social'] },
];

function UserCard({
  user,
  isFriend,
  onToggle,
}: {
  user: User;
  isFriend: boolean;
  onToggle: () => void;
}) {
  return (
    <View style={styles.card}>
      <View style={styles.cardAvatar}>
        <Text style={styles.cardAvatarText}>{user.displayName[0]}</Text>
      </View>
      <View style={styles.cardInfo}>
        <Text style={styles.cardName}>{user.displayName}</Text>
        <Text style={styles.cardHandle}>@{user.handle}</Text>
        {user.vibes.length > 0 && (
          <Text style={styles.cardVibes}>{user.vibes.join(' · ')}</Text>
        )}
      </View>
      <TouchableOpacity
        style={isFriend ? styles.btnFriend : styles.btnAdd}
        onPress={onToggle}
        activeOpacity={0.7}
      >
        <Text style={isFriend ? styles.btnFriendText : styles.btnAddText}>
          {isFriend ? 'Friends' : '+ Add'}
        </Text>
      </TouchableOpacity>
    </View>
  );
}

export default function FriendsScreen() {
  const insets = useSafeAreaInsets();
  const [query, setQuery] = useState('');
  const [friendIds, setFriendIds] = useState<Set<string>>(new Set(['2', '7']));

  const toggleFriend = (id: string) => {
    setFriendIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const isSearching = query.trim().length > 0;

  const searchResults = useMemo(() => {
    if (!isSearching) return [];
    const q = query.trim().toLowerCase();
    return MOCK_USERS.filter(
      (u) =>
        u.displayName.toLowerCase().includes(q) ||
        u.handle.toLowerCase().includes(q) ||
        u.vibes.some((v) => v.toLowerCase().includes(q))
    );
  }, [query, isSearching]);

  const friends = useMemo(
    () => MOCK_USERS.filter((u) => friendIds.has(u.id)),
    [friendIds]
  );

  return (
    <KeyboardAvoidingView
      style={{ flex: 1 }}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <View style={[styles.container, { paddingTop: insets.top }]}>
        {/* Header */}
        <View style={styles.header}>
          <Text style={styles.headerTitle}>Friends</Text>
          <Text style={styles.headerSub}>See what your crew is up to</Text>
        </View>

        {/* Search bar */}
        <View style={styles.searchWrap}>
          <TextInput
            style={styles.searchInput}
            value={query}
            onChangeText={setQuery}
            placeholder="Find people..."
            placeholderTextColor="#999"
            returnKeyType="search"
            autoCapitalize="none"
          />
        </View>

        <ScrollView
          contentContainerStyle={styles.list}
          keyboardShouldPersistTaps="handled"
          showsVerticalScrollIndicator={false}
        >
          {isSearching ? (
            searchResults.length === 0 ? (
              <Text style={styles.emptyLabel}>No users found</Text>
            ) : (
              searchResults.map((u) => (
                <UserCard
                  key={u.id}
                  user={u}
                  isFriend={friendIds.has(u.id)}
                  onToggle={() => toggleFriend(u.id)}
                />
              ))
            )
          ) : (
            <>
              <Text style={styles.sectionLabel}>
                {friends.length > 0 ? `Friends · ${friends.length}` : 'No friends yet'}
              </Text>
              {friends.length === 0 ? (
                <Text style={styles.emptyLabel}>Search for people by name to add them.</Text>
              ) : (
                friends.map((u) => (
                  <UserCard
                    key={u.id}
                    user={u}
                    isFriend={true}
                    onToggle={() => toggleFriend(u.id)}
                  />
                ))
              )}

              {friends.length > 0 && (
                <>
                  <Text style={[styles.sectionLabel, { marginTop: 8 }]}>
                    People you may know
                  </Text>
                  {MOCK_USERS.filter((u) => !friendIds.has(u.id)).map((u) => (
                    <UserCard
                      key={u.id}
                      user={u}
                      isFriend={false}
                      onToggle={() => toggleFriend(u.id)}
                    />
                  ))}
                </>
              )}
            </>
          )}
        </ScrollView>
      </View>
    </KeyboardAvoidingView>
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
    paddingBottom: 16,
  },
  headerTitle: {
    fontSize: 34,
    fontWeight: '800',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
    letterSpacing: -0.5,
  },
  headerSub: {
    fontSize: 14,
    fontWeight: '500',
    fontFamily: Fonts.rounded,
    color: '#999',
    marginTop: 2,
  },
  searchWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    marginHorizontal: 20,
    marginBottom: 16,
    backgroundColor: '#fff',
    borderRadius: 16,
    borderWidth: 1.5,
    borderColor: '#EBEBEB',
    paddingHorizontal: 16,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.05,
    shadowRadius: 6,
    elevation: 2,
  },
  searchInput: {
    flex: 1,
    paddingVertical: 13,
    fontSize: 16,
    fontFamily: Fonts.sans,
    color: '#2D2D2D',
  },
  list: {
    paddingHorizontal: 20,
    paddingBottom: 120,
    gap: 12,
  },
  sectionLabel: {
    fontSize: 13,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#888',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
    marginBottom: 4,
  },
  emptyLabel: {
    fontSize: 14,
    fontFamily: Fonts.sans,
    color: '#AAA',
    textAlign: 'center',
    marginTop: 12,
  },
  card: {
    backgroundColor: '#fff',
    borderRadius: 18,
    padding: 16,
    flexDirection: 'row',
    alignItems: 'center',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 1 },
    shadowOpacity: 0.06,
    shadowRadius: 8,
    elevation: 2,
    gap: 12,
  },
  cardAvatar: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: '#F0EDE8',
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardAvatarText: {
    fontSize: 18,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  cardInfo: {
    flex: 1,
    gap: 2,
  },
  cardName: {
    fontSize: 16,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
    color: '#2D2D2D',
  },
  cardHandle: {
    fontSize: 13,
    fontFamily: Fonts.sans,
    color: '#999',
  },
  cardVibes: {
    fontSize: 12,
    fontFamily: Fonts.rounded,
    color: '#BBBBBB',
    marginTop: 2,
  },
  btnAdd: {
    backgroundColor: '#2D2D2D',
    borderRadius: 12,
    paddingHorizontal: 16,
    paddingVertical: 8,
  },
  btnAddText: {
    color: '#fff',
    fontSize: 14,
    fontWeight: '700',
    fontFamily: Fonts.rounded,
  },
  btnFriend: {
    backgroundColor: '#F3F3F3',
    borderRadius: 12,
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderWidth: 1.5,
    borderColor: '#E8E8E8',
  },
  btnFriendText: {
    color: '#555',
    fontSize: 14,
    fontWeight: '600',
    fontFamily: Fonts.rounded,
  },
});
