"""S51-B C1-v2 diagnostic F: resend each sealed failed request once, never into C1.

Separate package on purpose: `s51_b_c1.runner.runner_implementation()` (the C1-v2
producer) and `s51_b_c1_operational.driver.implementation()` (the C1 session binding)
hash every file of their own packages, so nothing here changes either. The producer
is imported and reused unchanged; the F binding includes it and requires its hash.
"""
