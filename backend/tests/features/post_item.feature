Feature: Post a found item
  A finder reports a found item with photo, category, place and date.

  Scenario: A valid post appears in active search
    When a finder posts a "Wallet" found at "Library" on "2026-12-01" with answer "red star"
    Then the item is in active search results

  Scenario: A post without a place is rejected with a useful message
    When a finder posts a "Wallet" found at "" on "2026-12-01" with answer "red star"
    Then the action is rejected with "place is required"
