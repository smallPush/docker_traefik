import unittest
from unittest.mock import patch, MagicMock
import json
import subprocess

try:
    from . import config_utils
    from .config_utils import get_docker_compose_config
except ImportError:
    import config_utils
    from config_utils import get_docker_compose_config

class TestConfigUtils(unittest.TestCase):
    def setUp(self):
        # Save the original global cached config before each test to ensure test isolation and preserve cache
        self._original_cache = config_utils._cached_config
        config_utils._cached_config = None

    def tearDown(self):
        # Restore the original global cached config after each test to prevent leaking mocks and preserve the cache for other test classes
        config_utils._cached_config = self._original_cache

    @patch('subprocess.run')
    def test_get_docker_compose_config_success(self, mock_run):
        """Test successful loading and parsing of docker compose config."""
        mock_result = MagicMock()
        mock_result.stdout = '{"services": {"web": {"image": "nginx"}}}'
        mock_run.return_value = mock_result

        config = get_docker_compose_config()

        self.assertEqual(config, {"services": {"web": {"image": "nginx"}}})
        mock_run.assert_called_once_with(
            ['docker', 'compose', 'config', '--format', 'json'],
            capture_output=True,
            text=True,
            check=True
        )

    @patch('subprocess.run')
    def test_get_docker_compose_config_cached(self, mock_run):
        """Test that subsequent calls return the cached config."""
        mock_result = MagicMock()
        mock_result.stdout = '{"services": {"web": {"image": "nginx"}}}'
        mock_run.return_value = mock_result

        # First call should execute subprocess.run
        config1 = get_docker_compose_config()
        self.assertEqual(config1, {"services": {"web": {"image": "nginx"}}})
        mock_run.assert_called_once()

        # Second call should return cached result without calling subprocess.run again
        mock_run.reset_mock()
        config2 = get_docker_compose_config()
        self.assertEqual(config2, {"services": {"web": {"image": "nginx"}}})
        mock_run.assert_not_called()

    @patch('subprocess.run')
    def test_get_docker_compose_config_called_process_error(self, mock_run):
        """Test that CalledProcessError raises SkipTest."""
        mock_run.side_effect = subprocess.CalledProcessError(
            returncode=1,
            cmd=['docker', 'compose', 'config', '--format', 'json'],
            stderr="Failed to run docker compose"
        )

        with self.assertRaises(unittest.SkipTest) as context:
            get_docker_compose_config()

        self.assertIn("Failed to run 'docker compose config'", str(context.exception))

    @patch('subprocess.run')
    def test_get_docker_compose_config_json_decode_error(self, mock_run):
        """Test that JSONDecodeError raises SkipTest."""
        # mock_result setup directly mimics a situation where subprocess outputs invalid json
        mock_result = MagicMock()
        mock_result.stdout = "{"
        mock_run.return_value = mock_result

        with self.assertRaises(unittest.SkipTest) as context:
            get_docker_compose_config()

        self.assertIn("Failed to parse JSON from 'docker compose config'", str(context.exception))

    @patch('subprocess.run')
    def test_get_docker_compose_config_file_not_found_error(self, mock_run):
        """Test that FileNotFoundError raises SkipTest."""
        mock_run.side_effect = FileNotFoundError("No such file or directory: 'docker'")

        with self.assertRaises(unittest.SkipTest) as context:
            get_docker_compose_config()

        self.assertIn("The 'docker' command was not found", str(context.exception))

class TestCachePreservation(unittest.TestCase):
    def test_warm_cache_survives_another_test_case(self):
        previous = config_utils._cached_config
        warmed = {"services": {"traefik": {"image": "traefik:v3.6"}}}
        try:
            config_utils._cached_config = warmed
            case = TestConfigUtils('test_get_docker_compose_config_success')
            result = case.run()
            self.assertTrue(result.wasSuccessful(), result.errors + result.failures)
            with patch('subprocess.run') as mock_run:
                mock_run.return_value.stdout = '{}'
                config = get_docker_compose_config()
                mock_run.assert_not_called()
                self.assertIs(config, warmed)
        finally:
            config_utils._cached_config = previous


if __name__ == '__main__':
    unittest.main()
