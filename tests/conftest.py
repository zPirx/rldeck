# tests/conftest.py

import pytest

@pytest.fixture(scope="session", autouse=True)
def register_all_components():
    """
    This fixture runs once per test session and automatically imports all
    modules containing component registrations. This ensures that all global
    registries (for environments, agents, algorithms, etc.) are populated
    before any tests that might need them are executed.
    """
    try:
        # Core environment and ruleset registrations
        import src.engine.environments.grid_world.grid_world_env
        import src.engine.rulesets.snake.snake_ruleset
        import src.engine.rules.food_spawner

        # Feature extractor registrations
        import src.engine.features.core_grid.extractor
        import src.engine.features.multi_agent.extractor
        import src.engine.features.objective.extractor
        import src.engine.features.snake_body.extractor

        # Agent and Algorithm registrations
        import src.agents.dqn.dqn_agent
        import src.agents.marl.maddpg_agent
        import src.agents.ppo.ppo_agent
        import src.agents.dqn.algorithms
        import src.agents.ppo.ppo_algorithm

    except ImportError as e:
        pytest.fail(f"Failed to import a module required for component registration: {e}")
