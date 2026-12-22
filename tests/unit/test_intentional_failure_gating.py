# TEMPORARY intentional failure to verify unit-test gating (Req 3c). Do not merge.
def test_intentional_failure_gating():
    assert 1 == 2, 'intentional gating failure'



# trigger gating job
