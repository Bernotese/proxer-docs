// The navigation of the site. Every page has exactly one place here; a page that is not listed is not built into
// the navigation. The order is the order a new user needs things in.
const p = (dir, ...slugs) => slugs.map((s) => `${dir}/${s}`);

export const sidebar = [
	{ label: 'Start', items: ['start/what-is-proxer', 'start/quickstart', 'start/tour'] },
	{ label: 'How Proxer works', items: p('concepts', 'architecture', 'workspace', 'plan-and-rollout', 'modules-and-hub', 'secrets', 'safety-nets') },
	{ label: 'Set up', items: p('setup', 'requirements', 'install', 'first-login', 'first-image', 'first-machine', 'users-and-login',
		'connections', 'notifications', 'git-remote', 'proxmox-cluster') },
	{ label: 'Machines', items: p('machines', 'create', 'states', 'disks-and-network', 'containers', 'users', 'rollout', 'change-rename-delete', 'import',
		'images', 'physical-hosts', 'drift', 'updates', 'optimization') },
	{ label: 'Software', items: p('software', 'modules', 'hub', 'variables', 'secrets', 'onepassword', 'apps', 'service-checks', 'write-a-module',
		'write-an-app-set') },
	{ label: 'Network and storage', items: [...p('network', 'addresses', 'dns', 'proxy', 'certificates'),
		...p('storage', 'nas', 'machine-backups', 'restore-a-machine', 'restore-tests')] },
	{ label: 'The whole lab', items: ['overview/dashboard', 'overview/map', 'overview/energy', 'overview/documentation'] },
	{ label: 'Automation', items: p('automation', 'jobs', 'triggers-and-schedules', 'checks', 'daily-summary', 'runs-and-history') },
	{ label: 'AI agents', items: p('ai', 'overview', 'chat', 'permissions', 'connect-mcp', 'hermes', 'working-with-agents', 'api-and-cli', 'mcp-tools') },
	{ label: 'Operate Proxer', items: p('operate', 'backup', 'restore', 'update', 'rollback', 'service', 'security', 'troubleshooting') },
	{ label: 'Reference', collapsed: true, items: p('reference', 'cli', 'api', 'workspace-files', 'settings', 'module-yaml', 'app-set-yaml',
		'job-actions', 'roles-and-scopes', 'environment', 'installer', 'notification-events', 'shortcuts', 'glossary') },
];
