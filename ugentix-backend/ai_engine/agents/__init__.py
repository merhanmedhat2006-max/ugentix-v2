from .accessibility import AccessibilityAgent
from .explorer import ExplorerAgent
from .frustrated import FrustratedAgent
from .goal_oriented import GoalOrientedAgent

AGENT_CLASSES = {c.agent_type: c for c in (ExplorerAgent, GoalOrientedAgent, FrustratedAgent, AccessibilityAgent)}
