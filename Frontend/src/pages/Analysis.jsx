import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import axios from 'axios';
import { API, authHeaders } from '../api';
import { waitForJob } from '../jobs';
import { health, errorMessage } from '../analysis';

const card = 'rounded-2xl border border-line bg-surface p-5 space-y-4 min-w-0 break-words';
const action = 'rounded-xl bg-accent text-on-accent font-bold px-4 py-3 disabled:opacity-50 print:hidden';
const heading = 'font-display text-xl font-bold';

export default function Analysis() {
  const { owner, name } = useParams();
  const repo = owner + '/' + name;
  return <Report key={repo} repo={repo} />;
}

function Report({ repo }) {
  const url = API + '/github/repos/' + repo;
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [asking, setAsking] = useState(false);
  const [indexing, setIndexing] = useState(false);
  const [question, setQuestion] = useState('');
  const [answers, setAnswers] = useState([]);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    axios.get(url + '/analysis', { ...authHeaders(), signal: controller.signal })
      .then(response => setData(response.data))
      .catch(err => { if (!controller.signal.aborted) setError(errorMessage(err)); });
    return () => controller.abort();
  }, [url, refresh]);

  async function run(task) {
    const setBusy = task === 'ask' ? setAsking : setIndexing;
    setBusy(true);
    setError('');
    try {
      const response = await axios.post(url + '/' + task, task === 'ask' ? { question } : {}, authHeaders());
      const result = await waitForJob(response);
      if (task === 'index') setRefresh(n => n + 1);
      else {
        setAnswers(previous => [{ question, ...result.data }, ...previous]);
        setQuestion('');
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="max-w-6xl mx-auto px-4 sm:px-8 py-8 space-y-5 text-sm">
      <Link className="font-semibold text-accent-text print:hidden" to="/dashboard">← Dashboard</Link>
      <header className="flex flex-wrap gap-4 items-center justify-between">
        <div>
          <p className="text-muted">Repository analysis</p>
          <h1 className="font-display text-3xl font-bold break-all">{repo}</h1>
        </div>
        <div className="flex gap-4 items-center print:hidden">
          <Link to={'/repo/' + repo}>Review PRs →</Link>
          <button className={action} disabled={!data} onClick={() => window.print()}>Print / Save PDF</button>
        </div>
      </header>
      {error && <p role="alert" className="text-high-text">{error} <button className="underline" onClick={() => { setError(''); setRefresh(n => n + 1); }}>Reload report</button></p>}
      {!data && !error && <p role="status">Reading repository structure…</p>}
      {data && <>
        {data.truncated && <p className="text-high-text">GitHub returned a partial file tree. Counts are incomplete.</p>}
        <section className={card}>
          <h2 className={heading}>Ask about this codebase</h2>
          <p className="text-ink-2">{data.indexed} indexed files · {data.indexed ? 'Ask AI searches the index first.' : 'Ask AI can read GitHub directly without indexing.'} Selected excerpts are sent to Gemini.</p>
          <form className="flex flex-wrap gap-2 print:hidden" onSubmit={e => { e.preventDefault(); if (question.trim() && !asking) run('ask'); }}>
            <input className="flex-1 min-w-0 basis-56 rounded-xl border border-line px-3 py-3 bg-surface-2" aria-label="Repository question" placeholder="How does a request reach the database?" maxLength={1200} value={question} disabled={asking} onChange={e => setQuestion(e.target.value)} />
            <button className={action} disabled={asking || !question.trim()}>{asking ? 'Thinking…' : 'Ask AI'}</button>
            <button type="button" disabled={indexing} className="px-3 font-semibold border border-line rounded-xl" onClick={() => run('index')}>{indexing ? 'Indexing…' : data.indexed ? 'Refresh index' : 'Index code'}</button>
          </form>
          {answers.map((a, i) => <article className="border-t border-line pt-4 space-y-2" key={answers.length-i}>
            <h3 className="font-bold">{a.question}</h3>
            <p className="whitespace-pre-wrap">{a.answer}</p>
            <p className="text-muted">{a.mode === 'github' ? 'Direct GitHub excerpts' : 'Indexed search'}</p>
            {a.sources.map((s, j) => <p className="text-xs font-mono" key={s}>[{j+1}] {s}</p>)}
            {a.tokens != null && <p className="text-muted">{a.tokens} answer request tokens {a.cost != null && ' · Estimated $' + a.cost.toFixed(5)}</p>}
          </article>)}
        </section>
        <div className="grid md:grid-cols-2 gap-4">
          <section className={card}>
            <h2 className={heading}>Project structure</h2>
            <p>{data.files} files · {data.source} source files · Commit {data.sha.slice(0,7)}</p>
            <Bars items={Object.entries(data.extensions).sort((a,b) => b[1]-a[1])} />
            <details><summary className="cursor-pointer font-semibold">Source folders ({Object.keys(data.groups).length})</summary>
              <ul className="ml-2 pl-4 border-l border-line">{Object.entries(data.groups).map(([folder,n]) => <li key={folder} className="py-1">↳ {folder} · {n} files</li>)}</ul>
            </details>
          </section>
          <section className={card}>
            <h2 className={heading}>Project health · {data.truncated ? 'Partial' : health(data.checks) + '/100'}</h2>
            <p className="text-muted">Each file check adds 25 points. Coverage and CI results are unverified.</p>
            {Object.entries(data.checks).map(([label,ok]) => <p key={label} className="flex justify-between gap-2"><span>{label}</span><strong className={ok ? 'text-ok-text' : 'text-muted'}>{ok ? 'Found' : 'Missing'}</strong></p>)}
          </section>
          <section className={card + ' md:col-span-2'}>
            <h2 className={heading}>Next steps</h2>
            <ul className="list-disc pl-5 space-y-1">
              {!data.indexed && <li>Index the repository for semantic search and import analysis.</li>}
              {!data.truncated && Object.entries(data.checks).filter(([,ok]) => !ok).map(([label]) =>
                <li key={label}>{recommendations[label] || 'Check ' + label}</li>)}
              {data.hotspots[0]?.branches > 0 && <li>Start a maintainability review with {data.hotspots[0].path}. Check nested conditions and missing tests.</li>}
              <li>{data.reviews.length ? 'Revisit the most recent review and verify its findings against the current branch.' : 'Review an open pull request to establish a baseline.'}</li>
            </ul>
          </section>
          {!!data.indexed && <>
            <section className={card}>
              <h2 className={heading}>Dependency map</h2>
              <p className="text-muted">Estimated references in indexed source files.</p>
              <Dependencies data={data} />
            </section>
            <section className={card}>
              <h2 className={heading}>Complexity hotspots</h2>
              <p className="text-muted">Review files with the most branching and loop keywords. Counts include comments and strings.</p>
              {data.hotspots.map(h => <p key={h.path}><strong>{h.path}</strong> · {h.branches} keywords in {h.lines} lines</p>)}
            </section>
          </>}
        </div>
        <section className={card}>
          <h2 className={heading}>Recent reviews</h2>
          {data.reviews.length > 1 && <div>
            <p className="text-muted mb-2">Findings per review ? oldest to newest</p>
            <div className="flex gap-1 items-end h-24">
              {data.reviews.slice().reverse().map((r,i) => <div key={i} className="flex-1 text-center text-xs rounded-t bg-surface-2 border-b-4 border-accent" title={'PR #' + r.number} style={{height: 20 + 70*r.findings/Math.max(1, ...data.reviews.map(row => row.findings)) + '%'}}>{r.findings}</div>)}
            </div>
          </div>}
          {!data.reviews.length && <p>No reviews yet.</p>}
          {data.reviews.map((r,i) => <details key={i} className="border-t border-line pt-3">
            <summary className="cursor-pointer font-semibold">#{r.number} · {new Date(r.date).toLocaleDateString()} · {r.findings} findings · {r.risk || 'unknown'} risk</summary>
            <p className="pt-2">{r.summary}</p>
          </details>)}
        </section>
      </>}
    </main>
  );
}

function Bars({ items }) {
  const max = Math.max(1, ...items.map(([,n]) => n));
  return <div className="space-y-2">{items.length ? items.map(([label,n]) =>
    <div key={label} className="grid grid-cols-[minmax(0,1fr)_1fr_auto] items-center gap-2">
      <span>{label}</span><span className="bg-accent rounded-full h-2" style={{width: 100*n/max + '%'}} /><span>{n}</span>
    </div>) : 'No matches found.'}</div>;
}


const recommendations = {
  README: 'Add a README with installation instructions and a working example.',
  'Documentation beyond README': 'Document module boundaries and the development workflow.',
  'Test files': 'Add regression tests for the main application flows.',
  'GitHub Actions': 'Check your CI setup and automate tests on pull requests.',
};

function Dependencies({ data }) {
  const [folder, setFolder] = useState('');
  return <>
    <select aria-label="Filter dependencies by folder" className="w-full bg-surface border border-line rounded-xl p-2" value={folder} onChange={e => setFolder(e.target.value)}>
      <option value="">All folders</option>
      {Object.keys(data.dependencies).sort().map(name => <option key={name}>{name}</option>)}
    </select>
    <div className="border-l-2 border-line pl-3">
      <p className="mb-2 font-semibold">{folder || 'Repository'} ? imports</p>
      <Bars items={data.dependencies[folder] ?? data.imports} />
    </div>
  </>;
}
