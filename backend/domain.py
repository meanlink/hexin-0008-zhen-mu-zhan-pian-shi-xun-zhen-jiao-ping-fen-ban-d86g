from fastapi import APIRouter

from needle.boundary import compute
from needle.demo import seed
from needle.workbench import router as felts
from needle.practice import router as practice

router = APIRouter()
router.include_router(felts)
router.include_router(practice)

JOBS = {"boundary": compute}
