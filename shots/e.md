# Shot list E: AI agents

Example names of `CONTRIBUTING.md`: machines `web01`, `db01`, `docs01`, user `admin`.

| Name | Address | What has to be visible | Part of the page |
|---|---|---|---|
| `users-api-tokens` | `#/users` | The card "API tokens" with three tokens: `agent` (scope write, "Deletions need approval" ticked, expires in 90 days), `report` (scope read), `ci-secrets` (scope "secrets only", with a secret environment). The form to create a token with name, scope, days and the button **Create token**, and the link "API docs" | the card "API tokens" |
| `deletions-waiting` | `#/deletions` | The shot of list D, used again in `ai/permissions`: one waiting request of the token `agent` to destroy `docs01` with its disk, the buttons **Reject** and **Approve and delete**, and one decided request below | whole page |
