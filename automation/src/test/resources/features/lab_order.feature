Feature: Synthetic laboratory order registration

  Scenario: UI-01 Register a valid fixture
    Given the synthetic laboratory sandbox is open
    When I enter patient "Demo Alex" and accession "LAB-0042" with test "CBC"
    And I submit the laboratory order
    Then the registration result contains "Registered"
    And the registration result contains "LAB-0042"

  Scenario: UI-02 Reject a non-synthetic patient
    Given the synthetic laboratory sandbox is open
    When I enter patient "Invalid" and accession "LAB-0042" with test "CBC"
    And I submit the laboratory order
    Then the registration result contains "Validation failed"
    And the "patient" field shows a validation error

  Scenario: UI-03 Reject a reserved accession
    Given the synthetic laboratory sandbox is open
    When I enter patient "Demo Alex" and accession "LAB-0001" with test "CBC"
    And I submit the laboratory order
    Then the registration result contains "Duplicate accession"

  Scenario: UI-04 Register at mobile width
    Given the synthetic laboratory sandbox is open
    And the viewport is mobile
    Then the registration form remains visible
    When I enter patient "Demo Alex" and accession "LAB-0042" with test "CBC"
    And I submit the laboratory order
    Then the registration result contains "Registered"

  @seeded
  Scenario: REG-01 Deliberate assertion failure for evidence
    Given the synthetic laboratory sandbox is open
    When I enter patient "Demo Alex" and accession "LAB-0042" with test "CBC"
    And I submit the laboratory order
    Then the registration result contains "INJECTED EXPECTATION"
