import 'package:flutter_test/flutter_test.dart';
import 'package:ifind_app/services/badge_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  setUp(() {
    SharedPreferences.setMockInitialValues({});
    BadgeService.badgeCount.value = 0;
  });

  group('BadgeService unread notification behavior', () {
    test('incoming messages increment per-chat and total unread counts', () async {
      final chats = <Map<String, dynamic>>[
        {'chat_id': 'c1', 'message_count': 3},
        {'id': 'c2', 'message_count': 2},
      ];

      final byChat = await BadgeService.getUnreadCountsByChat(chats);
      final total = await BadgeService.getUnreadMessageCount(chats);
      final unseenChats = await BadgeService.getUnseenChatCount(chats);

      expect(byChat, {'c1': 3, 'c2': 2});
      expect(total, 5);
      expect(unseenChats, 2);
    });

    test('opening a conversation clears its unread count without clearing others',
        () async {
      final chats = <Map<String, dynamic>>[
        {'chat_id': 'c1', 'message_count': 4},
        {'chat_id': 'c2', 'message_count': 2},
      ];

      await BadgeService.markChatOpened('c1', 4, chats: chats);

      final byChatAfterOpen = await BadgeService.getUnreadCountsByChat(chats);
      final seenIds = await BadgeService.getSeenChatIds();

      expect(seenIds.contains('c1'), isTrue);
      expect(seenIds.contains('c2'), isFalse);
      expect(byChatAfterOpen, {'c2': 2});
      expect(BadgeService.badgeCount.value, 2);
      expect(await BadgeService.getUnseenChatCount(chats), 1);

      // A new incoming message arrives on c1 -> unread count increments again.
      final updatedChats = <Map<String, dynamic>>[
        {'chat_id': 'c1', 'message_count': 6},
        {'chat_id': 'c2', 'message_count': 2},
      ];
      expect(await BadgeService.getUnreadCountsByChat(updatedChats),
          {'c1': 2, 'c2': 2});
      expect(await BadgeService.getUnreadMessageCount(updatedChats), 4);
    });

    test('handles corrupt stored data, missing IDs, and non-int counts safely',
        () async {
      SharedPreferences.setMockInitialValues({
        'seen_message_counts': '{not-valid-json',
        'seen_chat_ids': '',
      });

      final chats = <Map<String, dynamic>>[
        {'chat_id': '', 'message_count': 5},
        {'chat_id': 'c3', 'message_count': '7'},
        {'chat_id': 'c4', 'message_count': -3},
        {'chat_id': 'c5', 'message_count': null},
      ];

      final byChat = await BadgeService.getUnreadCountsByChat(chats);
      expect(byChat, {'c3': 7});
      expect(await BadgeService.getUnreadMessageCount(chats), 7);

      await BadgeService.saveSeenCount('c4', -10);
      expect(await BadgeService.getSeenCount('c4'), 0);
      await BadgeService.saveSeenCount('', 5);
      expect(await BadgeService.getSeenCount(''), 0);
    });
  });
}
