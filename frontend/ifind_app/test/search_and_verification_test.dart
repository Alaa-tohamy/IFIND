import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:ifind_app/services/api_service.dart';
import 'package:ifind_app/views/lost_screen.dart';

void main() {
  group('US10: LostSearchEmptyState widget', () {
    testWidgets('shows friendly empty message and triggers clear filters',
        (WidgetTester tester) async {
      var cleared = false;

      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: LostSearchEmptyState(
              onClearFilters: () => cleared = true,
            ),
          ),
        ),
      );

      expect(find.text('No matching items found'), findsOneWidget);
      expect(
        find.text('Try adjusting your keywords or filters.'),
        findsOneWidget,
      );
      expect(find.text('Clear filters'), findsOneWidget);

      await tester.tap(find.text('Clear filters'));
      await tester.pump();
      expect(cleared, isTrue);
    });
  });

  group('US26: Unverified account 403 error formatting', () {
    test('formats email verification 403 clearly', () {
      const status = 403;
      const body = {'detail': 'Please verify your email first'};

      expect(ApiService.isVerificationError(status, body), isTrue);
      expect(
        ApiService.formatErrorMessage(status, body, fallback: 'Search failed'),
        'Please verify your email address before continuing.',
      );
    });

    test('formats National ID verification 403 clearly', () {
      const status = 403;
      const body = {'detail': 'National ID is not verified'};

      expect(ApiService.isVerificationError(status, body), isTrue);
      expect(
        ApiService.formatErrorMessage(
          status,
          body,
          fallback: 'Submission failed',
        ),
        'Your National ID is not verified yet. Please complete National ID verification to post or search items.',
      );
    });

    test('handles generic 403 and JSON string payloads cleanly', () {
      expect(
        ApiService.formatErrorMessage(403, null, fallback: 'Search failed'),
        'Your account is not fully verified. Please complete email and National ID verification to continue.',
      );
      expect(
        ApiService.formatErrorMessage(
          403,
          '{"detail":"National ID is not verified"}',
          fallback: 'Search failed',
        ),
        'Your National ID is not verified yet. Please complete National ID verification to post or search items.',
      );
    });

    test('preserves non-403 backend validation details', () {
      const body = {'detail': 'Unknown district'};
      expect(ApiService.isVerificationError(422, body), isFalse);
      expect(
        ApiService.formatErrorMessage(422, body, fallback: 'Search failed'),
        'Unknown district',
      );
    });
  });
}
