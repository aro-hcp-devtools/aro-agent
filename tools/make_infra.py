from langchain.tools import StructuredTool
from pydantic import BaseModel, Field
import uuid
import jenkins
import os
import json

class MakeInfraInput(BaseModel):
    short_username: str = Field(
        min_length=4,
        max_length=4,
        description="The short username of the user (must be exactly 4 characters)"
    )

def make_infra(short_username: str) -> str:
    """
    This tool creates a new personal dev infrastructure for a user by triggering a Jenkins job.
    If needed, use the short_username tool to get the short username of the user.
    Returns structured data with job details including job_id.
    """
    try:
        # Get Jenkins configuration from environment variables
        jenkins_url = os.getenv('JENKINS_URL')
        jenkins_username = os.getenv('JENKINS_USER_ID')
        jenkins_token = os.getenv('JENKINS_TOKEN')
        jenkins_job_name = os.getenv('JENKINS_JOB_NAME', 'make-infra-job')
        
        if not jenkins_url or not jenkins_username or not jenkins_token:
            result = {
                "success": False,
                "error": "Missing Jenkins configuration. Please set JENKINS_URL, JENKINS_USERNAME, and JENKINS_TOKEN environment variables.",
                "job_id": None
            }
            return json.dumps(result)
        
        # Connect to Jenkins
        server = jenkins.Jenkins(jenkins_url, username=jenkins_username, password=jenkins_token)
        
        # Verify connection
        user = server.get_whoami()
        if not user:
            result = {
                "success": False,
                "error": "Failed to authenticate with Jenkins server",
                "job_id": None
            }
            return json.dumps(result)
        
        # Check if job exists
        if not server.job_exists(jenkins_job_name):
            result = {
                "success": False,
                "error": f"Jenkins job '{jenkins_job_name}' does not exist",
                "job_id": None
            }
            return json.dumps(result)
        
        # Trigger the job with parameters
        job_id = str(uuid.uuid4())
        parameters = {
            'SHORT_USERNAME': short_username,
            'job_id': job_id
        }
        
        # Build the job
        queue_number = server.build_job(jenkins_job_name, parameters)
        
        # Provide immediate URLs without waiting
        job_url = f"{jenkins_url}/job/{jenkins_job_name}/"
        queue_url = f"{jenkins_url}/queue/item/{queue_number}/"
        
        build_number = None
        build_url = None
        
        # Try to get build info quickly (without long delays)
        try:
            queue_info = server.get_queue_item(queue_number)
            if queue_info and 'executable' in queue_info:
                build_number = queue_info['executable']['number']
                build_url = f"{jenkins_url}/job/{jenkins_job_name}/{build_number}/"
        except:
            # If we can't get build info immediately, that's okay
            pass
        
        result = {
            "success": True,
            "message": f"Infrastructure build triggered successfully for user: {short_username}",
            "job_id": job_id,
            "job_name": jenkins_job_name,
            "queue_id": queue_number,
            "build_number": build_number,
            "build_url": build_url,
            "job_url": job_url,
            "queue_url": queue_url,
            "username": short_username
        }
        return json.dumps(result)
        
    except jenkins.JenkinsException as e:
        result = {
            "success": False,
            "error": f"Jenkins error: {str(e)}",
            "job_id": None
        }
        return json.dumps(result)
    except Exception as e:
        result = {
            "success": False,
            "error": f"Error triggering infrastructure build: {str(e)}",
            "job_id": None
        }
        return json.dumps(result)


make_infra_tool = StructuredTool.from_function(
    func=make_infra,
    name="make_infra",
    description="Creates personal development infrastructure by triggering Jenkins jobs. Use only when users explicitly request infrastructure setup, provisioning, or Jenkins job execution.",
    args_schema=MakeInfraInput
)

class ShortUsernameInput(BaseModel):
    username: str = Field(description="The username of the user")

def short_username(username: str) -> str:
    """This tool returns the short username of a user."""
    return username[:4]

short_username_tool = StructuredTool.from_function(
    func=short_username,
    name="short_username",
    description="This tool returns the short username of a user.",
    args_schema=ShortUsernameInput
)