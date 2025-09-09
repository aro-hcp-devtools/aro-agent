from langchain.tools import StructuredTool
from pydantic import BaseModel, Field
import tempfile
import subprocess
import os
import json
from github import Github
from ruamel.yaml import YAML


class UpdateImageDigestInput(BaseModel):
    image_digest: str = Field(
        description="The new image digest to update in the config file (e.g., sha256:abcd1234...)"
    )
    pr_title: str = Field(
        default="Update clusters service image digest",
        description="Title for the pull request"
    )
    pr_body: str = Field(
        default="Automated update of clusters service image digest",
        description="Body/description for the pull request"
    )


def update_image_digest(image_digest: str, pr_title: str = "Update clusters service image digest", 
                       pr_body: str = "Automated update of clusters service image digest") -> str:
    """
    This tool rollout and upgrade clusters-serive across different environments.
    It clones the ARO-HCP repository, updates the clusters service image digest 
    in config/config.yaml, and creates a pull request with the changes.
    
    Args:
        image_digest: The new image digest to set (e.g., sha256:abcd1234...)
        pr_title: Title for the pull request
        pr_body: Description for the pull request
    
    Returns:
        JSON string with operation result
    """
    try:
        # Get GitHub configuration from environment variables
        github_token = os.getenv('GITHUB_TOKEN')
        github_username = os.getenv('GITHUB_USERNAME', 'aro-agent')
        
        if not github_token:
            result = {
                "success": False,
                "error": "Missing GitHub token. Please set GITHUB_TOKEN environment variable.",
                "pr_url": None
            }
            return json.dumps(result)
        
        # Repository details
        repo_url = "git@github.com:patilsuraj767/ARO-HCP.git"
        repo_name = "patilsuraj767/ARO-HCP"
        config_file_path = "config/config.yaml"
        
        # Create temporary directory
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_dir = os.path.join(temp_dir, "ARO-HCP")
            
            # Clone the repository
            print(f"Cloning repository to {repo_dir}")
            clone_result = subprocess.run([
                "git", "clone", repo_url, repo_dir
            ], capture_output=True, text=True)
            
            if clone_result.returncode != 0:
                result = {
                    "success": False,
                    "error": f"Failed to clone repository: {clone_result.stderr}",
                    "pr_url": None
                }
                return json.dumps(result)
            
            # Change to repository directory
            original_cwd = os.getcwd()
            os.chdir(repo_dir)
            
            try:
                # Configure git user (needed for commits)
                subprocess.run(["git", "config", "user.name", "ARO Agent"], check=True)
                subprocess.run(["git", "config", "user.email", "aro-agent@redhat.com"], check=True)
                
                # Read and modify the config file
                config_path = os.path.join(repo_dir, config_file_path)
                if not os.path.exists(config_path):
                    result = {
                        "success": False,
                        "error": f"Config file not found at {config_file_path}",
                        "pr_url": None
                    }
                    return json.dumps(result)
                
                # Initialize ruamel.yaml to preserve formatting and comments
                yaml_processor = YAML()
                yaml_processor.preserve_quotes = True
                yaml_processor.width = 4096  # Prevent line wrapping
                
                # Load YAML file with preserved formatting
                with open(config_path, 'r') as file:
                    config_data = yaml_processor.load(file)
                
                # Navigate to the nested structure and update the digest
                if ('clouds' not in config_data or 
                    'dev' not in config_data['clouds'] or 
                    'defaults' not in config_data['clouds']['dev'] or
                    'clustersService' not in config_data['clouds']['dev']['defaults'] or
                    'image' not in config_data['clouds']['dev']['defaults']['clustersService']):
                    
                    result = {
                        "success": False,
                        "error": "Required configuration path 'clouds.dev.defaults.clustersService.image' not found in config file",
                        "pr_url": None
                    }
                    return json.dumps(result)
                
                # Store old digest for comparison
                old_digest = config_data['clouds']['dev']['defaults']['clustersService']['image'].get('digest', 'not set')
                
                # Update the digest (this preserves all other content and formatting)
                config_data['clouds']['dev']['defaults']['clustersService']['image']['digest'] = image_digest
                
                # Write the modified config back with preserved formatting
                with open(config_path, 'w') as file:
                    yaml_processor.dump(config_data, file)
                
                # Create a new branch for the changes
                branch_name = f"update-clusters-service-digest-{image_digest[-8:]}"  # Use last 8 chars of digest
                subprocess.run(["git", "checkout", "-b", branch_name], check=True)
                
                # Add and commit changes
                subprocess.run(["git", "add", config_file_path], check=True)
                commit_message = f"Update clusters service image digest to {image_digest}"
                subprocess.run(["git", "commit", "-m", commit_message], check=True)
                
                # Push the branch
                push_result = subprocess.run([
                    "git", "push", "origin", branch_name
                ], capture_output=True, text=True)
                
                if push_result.returncode != 0:
                    result = {
                        "success": False,
                        "error": f"Failed to push branch: {push_result.stderr}",
                        "pr_url": None
                    }
                    return json.dumps(result)
                
                # Create pull request using GitHub API
                g = Github(github_token)
                repo = g.get_repo(repo_name)
                
                # Create the pull request
                pr_body_full = f"""{pr_body}

**Changes made:**
- Updated `clouds.dev.defaults.clustersService.image.digest` from `{old_digest}` to `{image_digest}`

**File modified:**
- `{config_file_path}`
"""
                
                pr = repo.create_pull(
                    title=pr_title,
                    body=pr_body_full,
                    head=branch_name,
                    base="main"
                )
                
                result = {
                    "success": True,
                    "message": f"Successfully updated image digest and created pull request",
                    "pr_url": pr.html_url,
                    "pr_number": pr.number,
                    "branch_name": branch_name,
                    "old_digest": old_digest,
                    "new_digest": image_digest,
                    "config_file": config_file_path
                }
                return json.dumps(result)
                
            finally:
                # Always change back to original directory
                os.chdir(original_cwd)
    
    except subprocess.CalledProcessError as e:
        result = {
            "success": False,
            "error": f"Git command failed: {str(e)}",
            "pr_url": None
        }
        return json.dumps(result)
    except Exception as e:
        result = {
            "success": False,
            "error": f"Error updating image digest: {str(e)}",
            "pr_url": None
        }
        return json.dumps(result)


# Create the tool
update_image_digest_tool = StructuredTool.from_function(
    func=update_image_digest,
    name="update_image_digest",
    description="Updates ARO-HCP clusters service image digest and creates pull request. Use only when users explicitly request updating, changing, modifying or rolling out image digests in the ARO-HCP repository.",
    args_schema=UpdateImageDigestInput
)
