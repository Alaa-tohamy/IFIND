Feature: Search and filter found items
  Owners search active items by category, place and date.

  Background:
    Given a found "Wallet" at "Library" on "2026-12-01" with answer "red star"
    And a found "Phone" at "Library" on "2026-12-03" with answer "cracked screen"
    And a found "Wallet" at "Cafeteria" on "2026-12-04" with answer "blue card"

  Scenario: Combined filters apply all selected conditions
    When I search for category "Wallet" at place "Library"
    Then the search returns 1 items

  Scenario: Date range filter returns only matching dates
    When I search from "2026-12-03" to "2026-12-04"
    Then the search returns 2 items

  Scenario: No matches produce an empty result
    When I search for category "Laptop" at place "Library"
    Then the search returns 0 items
