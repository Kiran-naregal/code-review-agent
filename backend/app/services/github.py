import re
import httpx
from app.config import settings

GITHUB_BLOB_PATTERN = re.compile(
    r"github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)"
)

class GitHubServiceError(Exception):
    pass

def parse_github_url(url: str) -> tuple[str, str, str, str]:
    """"Returns (owner, repo, branch, path) or raises GitHubServiceError."""
    match = GITHUB_BLOB_PATTERN.search(url)
    if not match:
        raise GitHubServiceError(
            "Invalid Github URL. Expected format: "
            "https://github.com/owner/repo/blob/branch/path/to/file"
        )
    return match.group(1), match.group(2), match.group(3), match.group(4)

async def fetch_github_file(url: str) -> str:
    """"Fetch raw file content from Github URL."""
    owner, repo, branch, path = parse_github_url(url)
    raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"

    header = {}
    if settings.github_token:
        header["Authorization"] = f"Bearer {settings.github_token}"
    async with httpx.AsyncClient() as clinet: 
        response = await clinet.get(raw_url, follow_redirects=True)
    
    if response.status_code == 404:
        raise GitHubServiceError(f"File not found: {raw_url}")
    if response.status_code != 200:
        raise GitHubServiceError(f"Github returned {response.status_code} from {raw_url}")
    filename = path.split("/")[-1]
    
    return response.text, filename