import { useState } from 'react';
import { Link } from 'react-router-dom';
import { BookIcon, GridIcon } from './Icons';

const tools = [
  {
    name: 'GitDiagram',
    origin: 'https://gitdiagram.com',
    action: 'Open architecture diagram',
    description: 'Explore how modules connect in an interactive diagram.',
    Icon: GridIcon,
  },
  {
    name: 'Gitingest',
    origin: 'https://gitingest.com',
    action: 'Open codebase digest',
    description: 'Get the directory tree and source files as text for AI analysis.',
    Icon: BookIcon,
  },
];

export default function RepoAnalysis({ repos, connected }) {
  const [selection, setSelection] = useState('');
  const repo = repos.find(r => r.full_name === selection)
    ?? repos.find(r => r.private === false) ?? repos[0];

  return (
    <section aria-labelledby="analysis-title" className="rounded-2xl border border-line bg-surface p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="analysis-title" className="font-display text-xl font-bold">Repository analysis</h2>
        {repo && (
          <select aria-label="Repository to analyze" value={repo.full_name}
            onChange={event => setSelection(event.target.value)}
            className="w-full sm:w-80 h-11 rounded-xl border border-line bg-surface px-3 text-sm font-semibold focus:border-accent">
            {repos.map(r => (
              <option key={r.id} value={r.full_name}>{r.full_name}{r.private ? ' (private)' : ''}</option>
            ))}
          </select>
        )}
      </div>
      {!repo ? (
        <p className="text-sm text-ink-2">{connected ? 'GitDiagram and Gitingest need a public repository. No repositories are available yet.' : 'Connect GitHub to explore public repositories with GitDiagram and Gitingest.'}</p>
      ) : (
        <>
          {repo.private === false ? (
            <div className="grid sm:grid-cols-2 gap-3">
              {tools.map(({ name, origin, action, description, Icon }) => (
                <a key={name} href={origin + '/' + repo.full_name} target="_blank" rel="noopener noreferrer"
                  className="rounded-xl border border-line bg-surface-2 p-4 hover:border-accent transition-colors">
                  <span className="flex items-center gap-2 font-bold"><Icon size={18} />{name}</span>
                  <p className="my-2 text-sm text-ink-2">{description}</p>
                  <span className="text-sm font-semibold">{action} ↗</span>
                </a>
              ))}
            </div>
          ) : (
            <p className="text-sm text-ink-2">Select a public repository to use GitDiagram or Gitingest. You can still explore this private repository and ask AI below.</p>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <Link className="rounded-xl px-4 py-3 bg-accent text-on-accent font-bold" to={'/analysis/' + repo.full_name}>Explore repository & ask AI →</Link>
            <Link className="font-semibold hover:underline" to={'/repo/' + repo.full_name}>Index code or review pull requests →</Link>
            {repo.private === false && <span className="text-muted">External tools open in a new tab with the public repository name.</span>}
          </div>
        </>
      )}
    </section>
  );
}
