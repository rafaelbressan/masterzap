// `npm install` runs this (the "prepare" script): it points git at .githooks,
// so the pre-push hook (`npm run verify`) is on in every clone without anyone
// having to remember `git config core.hooksPath .githooks`.
// Outside a git checkout (Vercel's build, a tarball) it does nothing.
import { execFileSync } from 'node:child_process';

try {
  execFileSync('git', ['rev-parse', '--is-inside-work-tree'], { stdio: 'ignore' });
  execFileSync('git', ['config', 'core.hooksPath', '.githooks'], { stdio: 'ignore' });
} catch {
  // no git, or not a repository: nothing to enable
}
