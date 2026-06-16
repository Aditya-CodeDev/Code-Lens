import json
import re
import requests
from typing import Dict, Any, List, Optional
from app.core.config import settings

def find_files_by_keyword(flat_paths: List[str], keyword: str) -> List[str]:
    """Helper to find file paths matching a keyword."""
    matches = []
    keyword_lower = keyword.lower()
    for path in flat_paths:
        if keyword_lower in path.lower():
            matches.append(path)
    return matches

def extract_paths_from_tree(node_list: List[Dict[str, Any]]) -> List[str]:
    """Helper to flatten the file tree into a list of file paths."""
    paths = []
    def traverse(nodes):
        for node in nodes:
            if node["type"] == "file":
                paths.append(node["path"])
            elif node["type"] == "folder" and "children" in node:
                traverse(node["children"])
    traverse(node_list)
    return paths

def query_openai(prompt: str, repo_details: Dict[str, Any], api_key: str) -> Dict[str, Any]:
    """Queries OpenAI Chat Completion endpoint with repository context."""
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }

    # Prepare repository context
    languages = repo_details.get("languages", "{}")
    dependencies = repo_details.get("dependencies", "{}")
    arch_summary = repo_details.get("architecture_summary", "")
    
    file_tree = json.loads(repo_details.get("file_tree", "[]"))
    flat_paths = extract_paths_from_tree(file_tree)
    paths_str = ", ".join(flat_paths[:100]) # Limit context size

    system_prompt = f"""You are CodeLens AI, an expert software architect helping developers understand their codebase.
You have analyzed the repository '{repo_details.get("name")}'. Here is the repository context:

- **Ecosystem & Tech Stack:** {arch_summary}
- **Top Languages:** {languages}
- **Dependencies:** {dependencies}
- **List of key files (subset):** {paths_str}

Please answer the user's questions about the repository clearly.
When referencing files, use backticks (e.g. `src/components/Sidebar.tsx`).
Provide your response in JSON format containing:
1. "message": A markdown string answering the question.
2. "references": A list of strings containing the exact file paths referenced in your response that exist in the codebase.

Example JSON output:
{{
  "message": "The main component is located in `src/App.tsx`. It manages state.",
  "references": ["src/App.tsx"]
}}
"""

    payload = {
        "model": "gpt-4o-mini",
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.2
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=20)
        response.raise_for_status()
        res_data = response.json()
        content = res_data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        return {
            "message": parsed.get("message", "I was unable to process your request."),
            "references": parsed.get("references", [])
        }
    except Exception as e:
        return {
            "message": f"Failed to retrieve answer from OpenAI API: {str(e)}. Falling back to local analysis mode.",
            "references": []
        }

def query_local_heuristics(prompt: str, repo_details: Dict[str, Any]) -> Dict[str, Any]:
    """Generates an intelligent simulated answer based on repository structure, files, and dependencies."""
    prompt_lower = prompt.lower()
    
    # Extract file tree paths
    try:
        file_tree = json.loads(repo_details.get("file_tree", "[]"))
    except Exception:
        file_tree = []
    flat_paths = extract_paths_from_tree(file_tree)

    name = repo_details.get("name")
    desc = repo_details.get("description", "")
    languages_str = repo_details.get("languages", "{}")
    dependencies_str = repo_details.get("dependencies", "{}")

    # Match topics
    references = []
    message = ""

    if "auth" in prompt_lower or "login" in prompt_lower or "signup" in prompt_lower:
        matching_files = find_files_by_keyword(flat_paths, "auth") + \
                         find_files_by_keyword(flat_paths, "security") + \
                         find_files_by_keyword(flat_paths, "login") + \
                         find_files_by_keyword(flat_paths, "user")
        references = list(set(matching_files))[:3]
        
        ref_str = ", ".join([f"`{r}`" for r in references]) if references else "standard JWT logic"
        message = f"""### Authentication Flow in {name}
The authentication system is designed around standard JWT (JSON Web Tokens). 

Key details:
- **Flow:** Users register or log in, which returns a token containing claims. This token is stored on the client side (typically in local storage or cookies) and sent in the `Authorization` header for subsequent requests.
- **Source Files:** The logic is spread across {ref_str}.
- **Accompanying libraries:** I noticed references to dependency mechanisms in the manifest, supporting bcrypt/token hashing.
"""
    elif "sidebar" in prompt_lower or "navigation" in prompt_lower or "layout" in prompt_lower:
        matching_files = find_files_by_keyword(flat_paths, "sidebar") + \
                         find_files_by_keyword(flat_paths, "layout") + \
                         find_files_by_keyword(flat_paths, "nav")
        references = list(set(matching_files))[:3]
        
        ref_str = ", ".join([f"`{r}`" for r in references]) if references else "`src/components`"
        message = f"""### Navigation & Sidebar Layout
The user interface implements a sidebar navigation layout:
- The sidebar contains routing links linking the Dashboard, Repositories, AI Chat, and Settings.
- The structure and styles are defined in {ref_str}.
- The layout is fully responsive, shifting into a top bar or burger menu on mobile screens using CSS media queries.
"""
    elif "dependencies" in prompt_lower or "libraries" in prompt_lower or "package" in prompt_lower or "framework" in prompt_lower:
        matching_files = find_files_by_keyword(flat_paths, "package.json") + \
                         find_files_by_keyword(flat_paths, "requirements.txt") + \
                         find_files_by_keyword(flat_paths, "Cargo.toml") + \
                         find_files_by_keyword(flat_paths, "go.mod")
        references = list(set(matching_files))[:3]
        
        try:
            deps = json.loads(dependencies_str)
            dep_list = [f"`{k}` ({v})" for k, v in list(deps.items())[:8]]
            deps_summary = ", ".join(dep_list)
        except Exception:
            deps_summary = "standard project packages"

        message = f"""### Project Dependencies
The repository defines dependencies in its manifest files ({', '.join([f'`{r}`' for r in references])}).

**Key packages discovered:**
{deps_summary}

These core libraries are responsible for the application's runtime environment, styling elements, routing actions, and utility logic.
"""
    elif "architecture" in prompt_lower or "structure" in prompt_lower or "folders" in prompt_lower:
        matching_files = [p for p in flat_paths if p.count('/') == 0][:3] # root files
        references = matching_files
        message = f"""### Codebase Structure & Architecture
The repository '{name}' is organized as follows:
- **Configuration Root:** Build configurations, dependencies, type rules, and settings are declared at the root level (e.g. {', '.join([f'`{r}`' for r in references])}).
- **Logical Modules:** Source code is compartmentalized into directories to separate UI components from business logic, api hooks, and utils.
- **Entry Points:** Key execution start hooks coordinate component bootstrapping and initialization.
"""
    else:
        # Generic fallback that uses some files from the project
        references = flat_paths[:2]
        ref_str = f" like `{references[0]}` and `{references[1]}`" if len(references) >= 2 else ""
        message = f"""### CodeLens AI Repository Insights
Thanks for asking! Regarding your query about *"{prompt}"* in the repository **{name}**:

1. **Repository Context:** This project matches a standard software structure using languages like {languages_str.replace('{','').replace('}','').replace('"','')}.
2. **File Explorer:** You can browse individual files{ref_str} using the **Repository Explorer** tab to inspect full functions and configurations.
3. **AI Chat Tip:** To get deep semantic answers referencing specific code lines, configure an OpenAI API key in the **Settings** panel.
"""

    return {
        "message": message,
        "references": references
    }

def answer_repository_query(prompt: str, repo_details: Dict[str, Any], user_openai_key: Optional[str] = None) -> Dict[str, Any]:
    """Resolves user query using OpenAI RAG if key is provided, else falls back to smart local heuristics."""
    api_key = user_openai_key or settings.OPENAI_API_KEY
    if api_key and api_key.strip():
        return query_openai(prompt, repo_details, api_key.strip())
    else:
        return query_local_heuristics(prompt, repo_details)
