Feature: Claim verification and admin approval
  Only a correct verification answer can lead to approval, and only one claim per item.

  Background:
    Given a found "Wallet" at "Library" on "2026-12-01" with answer "red star"
    And an admin

  Scenario: An owner submits a claim for an active item
    When owner "owner-1" submits a claim with answer "red star"
    Then claim 1 has status "pending"

  Scenario: A wrong verification answer cannot be approved
    When owner "owner-1" submits a claim with answer "blue moon"
    And the admin tries to approve claim 1
    Then the action is rejected with "incorrect"
    And claim 1 has status "pending"

  Scenario: A non-admin cannot approve a claim
    When owner "owner-1" submits a claim with answer "red star"
    And a regular user tries to approve claim 1
    Then the action is rejected with "admin access required"

  Scenario: A second approval for the same item is rejected
    When owner "owner-1" submits a claim with answer "red star"
    And owner "owner-2" submits a claim with answer "red star"
    And the admin approves claim 1
    And the admin tries to approve claim 2
    Then the action is rejected with "already has an approved claim"
    And claim 2 has status "pending"

  Scenario: A returned item disappears from active search
    When owner "owner-1" submits a claim with answer "red star"
    And the admin approves claim 1
    And the admin marks the item returned
    Then the item is not in active search results
