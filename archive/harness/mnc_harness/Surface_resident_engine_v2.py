"""Only the reviewed runtime-site loader fix selects a new resident session."""
from .Surface_resident_engine_v1 import SurfaceResidentEngine as OriginalEngine
from .Surface_resident_parent_v2 import SurfaceResidentSession


class SurfaceResidentEngine(OriginalEngine):
    def __init__(self,cold_engine,*,authority,owner):
        super().__init__(cold_engine,authority=authority,owner=owner)
        self.session=SurfaceResidentSession(authority,owner)
