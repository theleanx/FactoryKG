"""Categorical feature map shared by logistic baseline."""
def features(b,p):
    return {"activity":b.activity,"resource":b.resource or "(multiple)","previous":p.activity if p and p.activity else "(none)",
            "activity_resource":str((b.activity,b.resource)),
            "activity_previous":str((b.activity,p.activity if p else None)),
            "joint":str((b.activity,b.resource,p.activity if p else None))}
