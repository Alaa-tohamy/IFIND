import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Two independent trackers:
///
/// 1. **Seen chat IDs** — a set of chats the user has ever opened. Drives
///    the blue "NEW" pill in the chat list (per user, once only).
///
/// 2. **Seen message count** — per chat, the message count at the moment
///    the user last saw that conversation. Drives the red dot on the
///    nav-bar chat icon (per message, WhatsApp-style — every unseen
///    message bumps the counter).
class BadgeService {
  static const _seenChatIdsKey = 'seen_chat_ids';
  static const _seenMessageCountsKey = 'seen_message_counts';

  /// Live counter the nav bar listens to (per-message unread).
  static final ValueNotifier<int> badgeCount = ValueNotifier<int>(0);

  static int parseMessageCount(dynamic value) {
    int parsed = 0;
    if (value is int) {
      parsed = value;
    } else if (value is num) {
      parsed = value.toInt();
    } else if (value is String) {
      parsed = int.tryParse(value.trim()) ?? 0;
    }
    return parsed < 0 ? 0 : parsed;
  }

  // ── Per-user seen-chat tracking (drives blue NEW pill) ─────────────────────

  static Future<void> saveSeenChatId(String chatId) async {
    if (chatId.isEmpty) return;
    final prefs = await SharedPreferences.getInstance();
    final existing = prefs.getString(_seenChatIdsKey) ?? '';
    final ids = existing.isEmpty
        ? <String>{}
        : existing.split(',').where((e) => e.isNotEmpty).toSet();
    if (ids.add(chatId)) {
      await prefs.setString(_seenChatIdsKey, ids.join(','));
    }
  }

  static Future<Set<String>> getSeenChatIds() async {
    final prefs = await SharedPreferences.getInstance();
    final stored = prefs.getString(_seenChatIdsKey) ?? '';
    if (stored.isEmpty) return <String>{};
    return stored.split(',').where((e) => e.isNotEmpty).toSet();
  }

  /// Count of chats the user has never opened (for the list's blue NEW pill).
  static Future<int> getUnseenChatCount(
      List<Map<String, dynamic>> chats) async {
    if (chats.isEmpty) return 0;
    final seen = await getSeenChatIds();
    var count = 0;
    for (final chat in chats) {
      final id = (chat['chat_id'] ?? chat['id'])?.toString() ?? '';
      if (id.isNotEmpty && !seen.contains(id)) count++;
    }
    return count;
  }

  // ── Per-message seen-count tracking (drives nav-bar red dot) ───────────────

  static Future<Map<String, int>> _readSeenCounts() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_seenMessageCountsKey);
    if (raw == null || raw.isEmpty) return <String, int>{};
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! Map) return <String, int>{};
      final result = <String, int>{};
      decoded.forEach((k, v) {
        final key = k?.toString() ?? '';
        if (key.isNotEmpty) {
          result[key] = parseMessageCount(v);
        }
      });
      return result;
    } catch (_) {
      return <String, int>{};
    }
  }

  static Future<void> saveSeenCount(String chatId, int count) async {
    if (chatId.isEmpty) return;
    final safeCount = count < 0 ? 0 : count;
    final prefs = await SharedPreferences.getInstance();
    final map = await _readSeenCounts();
    map[chatId] = safeCount;
    await prefs.setString(_seenMessageCountsKey, jsonEncode(map));
  }

  static Future<int> getSeenCount(String chatId) async {
    if (chatId.isEmpty) return 0;
    final map = await _readSeenCounts();
    return map[chatId] ?? 0;
  }

  /// Per-chat unread counts (`{chatId: delta}`) using one prefs read.
  static Future<Map<String, int>> getUnreadCountsByChat(
      List<Map<String, dynamic>> chats) async {
    if (chats.isEmpty) return <String, int>{};
    final seenCounts = await _readSeenCounts();
    final result = <String, int>{};
    for (final chat in chats) {
      final id = (chat['chat_id'] ?? chat['id'])?.toString() ?? '';
      if (id.isEmpty) continue;
      final current = parseMessageCount(chat['message_count']);
      final seen = seenCounts[id] ?? 0;
      final delta = current - seen;
      if (delta > 0) {
        result[id] = delta;
      }
    }
    return result;
  }

  /// Sum of unseen messages across all chats — drives the red nav-bar dot.
  static Future<int> getUnreadMessageCount(
      List<Map<String, dynamic>> chats) async {
    final byChat = await getUnreadCountsByChat(chats);
    var total = 0;
    for (final delta in byChat.values) {
      total += delta;
    }
    return total;
  }

  /// Marks [chatId] seen up to [messageCount] and refreshes [badgeCount].
  static Future<void> markChatOpened(
    String chatId,
    int messageCount, {
    List<Map<String, dynamic>>? chats,
  }) async {
    if (chatId.isEmpty) return;
    await saveSeenChatId(chatId);
    await saveSeenCount(chatId, messageCount);
    if (chats != null) {
      badgeCount.value = await getUnreadMessageCount(chats);
    }
  }
}
