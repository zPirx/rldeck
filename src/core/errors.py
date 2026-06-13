# src/core/errors.py

class SnakeAIError(Exception):
    """Base exception class for all custom errors in the SnakeAI application."""
    pass

class ConfigError(SnakeAIError):
    """Exception raised for errors in configuration loading, validation, or access."""
    pass

class EnvironmentError(SnakeAIError):
    """Exception raised for errors originating from an environment (e.g., invalid state)."""
    pass

class AgentError(SnakeAIError):
    """Exception raised for errors originating from an agent (e.g., invalid action)."""
    pass

class ModelError(SnakeAIError):
    """Exception raised for errors in model building, loading, or execution."""
    pass

class TrainerError(SnakeAIError):
    """Exception raised for errors during the training process."""
    pass

class FeatureExtractionError(SnakeAIError):
    """Exception raised for errors during the feature extraction process."""
    pass

class PlayerError(SnakeAIError):
    """Exception raised for errors related to player actions or setup."""
    pass

class LLMIntegrationError(SnakeAIError):
    """Exception raised for errors related to LLM integration for config generation."""
    pass

class CheckpointError(TrainerError):
    """Specific exception for checkpoint loading or saving failures."""
    pass

class AgentLoaderError(SnakeAIError):
    """Specific exception for errors when loading a self-contained agent package."""
    pass
