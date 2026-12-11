"""Physical input slots are unchanged; MPU1/MPU3 anatomical roles are swapped."""
SITES=('C7 / upper back','T7 / middle back','L5 / lower back')
MODEL_ORDER=(0,1,2)  # upper, middle, lower
SPINE_ORDER=(2,1,0)  # lower to upper for the illustrated centerline
ROLE_VERSION=2

import time
class RoleProof:
 def __init__(self):self.received=None
 def ingest(self,line):
  if line.strip()=='MAP1,2,0,1,2':self.received=time.monotonic()
 def public(self,synthetic=False):
  verified=not synthetic and self.received is not None and time.monotonic()-self.received<1.2
  return dict(version=ROLE_VERSION,upper='MPU1 / D15-D14 / 0x68',middle='MPU2 / D15-D14 / 0x69',lower='MPU3 / D0-D1 / 0x68',firmware_verified=verified,synthetic=synthetic,pins_changed=False)
