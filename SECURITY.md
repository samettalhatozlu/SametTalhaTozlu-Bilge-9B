# Security

The assistant reads and, after approval, changes files on the user's computer, so its limits are enforced by code, not by the model.

| Risk | Protection | Where |
|---|---|---|
| Access outside the chosen folder | Absolute paths, `..`, `~`, escaping symlinks and Windows device names are refused | `src/assistant/sandbox.py` |
| Unwanted changes | Every write or move waits for approval; there is no delete tool; an overwritten file is backed up first | `src/assistant/web.py`, `sandbox.py` |
| Instructions hidden in a web page | Internet text never reaches the model while it can use tools. A Wikipedia passage is read in a separate call without tools, history or files | `src/assistant/online.py` |
| Other websites talking to the local server | The server listens on 127.0.0.1 only and checks `Host` and `Origin` | `src/assistant/web.py` |

Known limit: any program running under the same user account can reach the local server.

Please report a vulnerability through GitHub's private vulnerability reporting ("Security" tab), not in a public issue.
