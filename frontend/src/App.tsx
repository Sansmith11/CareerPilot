import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from 'react'
import { api, clearToken, getToken } from './api'
import type { Application, InterviewPreparation, Job, Match, Resume, User } from './types'

type Page = 'overview' | 'resumes' | 'jobs' | 'applications' | 'preparation'
type Toast = { text: string; tone: 'success' | 'error' }

const navItems: { id: Page; label: string; marker: string }[] = [
  { id: 'overview', label: 'Overview', marker: 'OV' },
  { id: 'resumes', label: 'My resumes', marker: 'RS' },
  { id: 'jobs', label: 'Job opportunities', marker: 'JB' },
  { id: 'applications', label: 'Application tracker', marker: 'AP' },
  { id: 'preparation', label: 'Interview prep', marker: 'IP' },
]

function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(Boolean(getToken()))
  const [page, setPage] = useState<Page>('overview')
  const [resumes, setResumes] = useState<Resume[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [applications, setApplications] = useState<Application[]>([])
  const [toast, setToast] = useState<Toast | null>(null)
  const [busy, setBusy] = useState(false)
  const [jobDialog, setJobDialog] = useState(false)
  const [editingJob, setEditingJob] = useState<Job | null>(null)
  const [match, setMatch] = useState<Match | null>(null)
  const [prep, setPrep] = useState<InterviewPreparation | null>(null)
  const [agentOutput, setAgentOutput] = useState<string | null>(null)

  const notify = (text: string, tone: Toast['tone'] = 'success') => {
    setToast({ text, tone })
    window.setTimeout(() => setToast(null), 3400)
  }

  const refresh = useCallback(async () => {
    const [resumeRows, jobRows, applicationRows] = await Promise.all([api.resumes(), api.jobs(), api.applications()])
    setResumes(resumeRows); setJobs(jobRows); setApplications(applicationRows)
  }, [])

  useEffect(() => {
    const unauthorized = () => { setUser(null); setResumes([]); setJobs([]); setApplications([]); setChecking(false) }
    window.addEventListener('careerpilot:unauthorized', unauthorized)
    if (getToken()) api.me().then(setUser).catch(() => clearToken()).finally(() => setChecking(false))
    return () => window.removeEventListener('careerpilot:unauthorized', unauthorized)
  }, [])

  useEffect(() => {
    if (user) refresh().catch((error: Error) => notify(error.message, 'error'))
  }, [user, refresh])

  const act = async (work: () => Promise<unknown>, success: string, after?: () => Promise<unknown>) => {
    setBusy(true)
    try { await work(); if (after) await after(); notify(success) }
    catch (error) { notify(error instanceof Error ? error.message : 'Something went wrong', 'error') }
    finally { setBusy(false) }
  }

  const logout = () => { clearToken(); setUser(null); setResumes([]); setJobs([]); setApplications([]); setPage('overview') }

  if (checking) return <div className="boot"><span className="brand-mark">CP</span><p>Getting your workspace ready…</p></div>
  if (!user) return <AuthScreen onSignedIn={setUser} notify={notify} />

  const title = navItems.find((item) => item.id === page)?.label ?? 'Overview'
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">CP</span><span><strong>careerpilot</strong><small>YOUR CAREER, IN MOTION</small></span></div>
        <div className="workspace-label">WORKSPACE</div>
        <nav aria-label="Main navigation">
          {navItems.map((item) => <button key={item.id} className={`nav-item ${page === item.id ? 'active' : ''}`} onClick={() => setPage(item.id)}>
            <span className="nav-icon">{item.marker}</span><span>{item.label}</span>{item.id === 'applications' && applications.length > 0 && <span className="nav-count">{applications.length}</span>}
          </button>)}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-tip"><span className="sparkle">✦</span><strong>Small steps add up.</strong><p>One thoughtful application today is progress.</p></div>
          <button className="profile-row" onClick={logout} title="Sign out"><span className="avatar">{initials(user.email)}</span><span className="profile-text"><strong>{user.email.split('@')[0]}</strong><small>{user.email}</small></span><span className="more">↗</span></button>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar"><div className="breadcrumb"><span>Workspace</span><b>/</b><strong>{title}</strong></div><div className="top-actions"><span className="date-chip">{new Intl.DateTimeFormat('en', { weekday: 'short', month: 'short', day: 'numeric' }).format(new Date())}</span><button className="avatar avatar-small" onClick={logout} aria-label="Sign out">{initials(user.email)}</button></div></header>
        <div className="page-wrap">
          {page === 'overview' && <Overview user={user} resumes={resumes} jobs={jobs} applications={applications} setPage={setPage} openJob={() => { setEditingJob(null); setJobDialog(true) }} onUpload={(file) => act(() => api.uploadResume(file), 'Resume uploaded', refresh)} onAgent={async () => act(async () => {
            if (!resumes.length && !jobs.length) throw new Error('Upload a resume or save a job first to start a career check-in.')
            const output = await api.runAgent({ request: 'Review my job search progress', ...(resumes[0] ? { resume_id: resumes[0].id } : {}), ...(jobs[0] ? { job_id: jobs[0].id } : {}) })
            if (output.status === 'failed') throw new Error(output.errors[0] || 'The career check-in could not complete.')
            setAgentOutput(`Career check-in · ${output.status}\n${output.history.map((row) => `${row.agent}: ${row.detail}`).join('\n')}`)
          }, 'Career check-in complete')} />}
          {page === 'resumes' && <Resumes resumes={resumes} busy={busy} onUpload={(file) => act(() => api.uploadResume(file), 'Resume uploaded', refresh)} onDelete={(id) => act(() => api.deleteResume(id), 'Resume removed', refresh)} />}
          {page === 'jobs' && <Jobs jobs={jobs} resumes={resumes} applications={applications} busy={busy} onAdd={() => { setEditingJob(null); setJobDialog(true) }} onEdit={(job) => { setEditingJob(job); setJobDialog(true) }} onDelete={(id) => act(() => api.deleteJob(id), 'Job removed', refresh)} onMatch={(resumeId, jobId) => act(async () => setMatch(await api.match(resumeId, jobId)), 'Match report ready')} onApply={(jobId) => act(() => api.createApplication(jobId), 'Added to your application tracker', refresh)} onGenerate={(kind, resumeId, jobId, format) => act(async () => { const doc = await api.generateDocument(kind, resumeId, jobId, format); await api.download(doc.download_url, doc.filename) }, 'Your document is ready')} />}
          {page === 'applications' && <Applications applications={applications} jobs={jobs} busy={busy} onUpdate={(id, status) => act(() => api.updateApplication(id, { status }), 'Application updated', refresh)} onDelete={(id) => act(() => api.deleteApplication(id), 'Application removed', refresh)} />}
          {page === 'preparation' && <Preparation resumes={resumes} jobs={jobs} prep={prep} busy={busy} onGenerate={async (resumeId, jobId) => act(async () => setPrep(await api.interview(resumeId, jobId)), 'Interview practice ready')} />}
        </div>
      </main>
      {jobDialog && <JobDialog job={editingJob} onClose={() => { setJobDialog(false); setEditingJob(null) }} onSubmit={(values) => act(async () => { if (editingJob) await api.updateJob(editingJob.id, values); else await api.createJob(values); setJobDialog(false); setEditingJob(null) }, editingJob ? 'Opportunity updated' : 'Opportunity saved', refresh)} busy={busy} />}
      {match && <MatchDialog match={match} onClose={() => setMatch(null)} />}
      {agentOutput && <div className="overlay" onMouseDown={(event) => event.target === event.currentTarget && setAgentOutput(null)}><div className="modal"><div className="modal-head"><div><span className="eyebrow">CAREERPILOT AGENT</span><h2>Your career check-in</h2></div><button className="icon-button" onClick={() => setAgentOutput(null)}>×</button></div><pre className="agent-output">{agentOutput}</pre><button className="button primary full" onClick={() => setAgentOutput(null)}>Done</button></div></div>}
      {toast && <div className={`toast ${toast.tone}`} role="status"><span>{toast.tone === 'success' ? '✓' : '!'}</span>{toast.text}</div>}
    </div>
  )
}

function AuthScreen({ onSignedIn, notify }: { onSignedIn: (user: User) => void; notify: (text: string, tone?: Toast['tone']) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setError(''); setLoading(true)
    try {
      if (mode === 'register') await api.register(email, password)
      await api.login(email, password)
      onSignedIn(await api.me())
      notify(mode === 'register' ? 'Your CareerPilot account is ready' : 'Welcome back')
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Please try again') }
    finally { setLoading(false) }
  }
  return <div className="auth-layout">
    <section className="auth-story"><div className="brand brand-light"><span className="brand-mark">CP</span><span><strong>careerpilot</strong><small>YOUR CAREER, IN MOTION</small></span></div>
      <div className="story-content"><div className="eyebrow light-eyebrow">A CALMER WAY TO FIND YOUR NEXT ROLE</div><h1>Your next chapter<br /><em>starts here.</em></h1><p>Keep your search focused, your materials sharp, and your momentum yours.</p>
        <div className="story-note"><span className="quote-mark">“</span><div><p>Less juggling tabs. More making progress.</p><small>One workspace for the whole search.</small></div></div>
      </div><div className="auth-foot">Built to keep your story yours.</div>
    </section>
    <section className="auth-form-area"><form className="auth-card" onSubmit={submit}><div className="eyebrow">WELCOME TO CAREERPILOT</div><h2>{mode === 'login' ? 'Sign in to your workspace' : 'Create your account'}</h2><p className="muted">{mode === 'login' ? 'Pick up where you left off.' : 'A focused home for your job search.'}</p>
      {error && <div className="inline-error" role="alert">{error}</div>}
      {mode === 'register' && <label className="field-label">Email address<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required placeholder="you@example.com" /></label>}
      {mode === 'login' && <label className="field-label">Email address<input type="email" autoComplete="username" value={email} onChange={(event) => setEmail(event.target.value)} required placeholder="you@example.com" /></label>}
      <label className="field-label">Password<input type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={(event) => setPassword(event.target.value)} minLength={mode === 'register' ? 12 : 1} maxLength={128} required placeholder={mode === 'register' ? 'At least 12 characters' : 'Enter your password'} /></label>
      <button className="button primary full auth-submit" disabled={loading}>{loading ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'} <span>→</span></button>
      <div className="auth-switch">{mode === 'login' ? 'New to CareerPilot?' : 'Already have an account?'} <button type="button" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}>{mode === 'login' ? 'Create an account' : 'Sign in'}</button></div>
      {mode === 'register' && <small className="privacy-note">Your resumes and job search data are private to your account.</small>}
    </form><div className="auth-bottom">CareerPilot <span>·</span> A thoughtful job search starts with a little structure.</div></section>
  </div>
}

function Overview({ user, resumes, jobs, applications, setPage, openJob, onUpload, onAgent }: { user: User; resumes: Resume[]; jobs: Job[]; applications: Application[]; setPage: (page: Page) => void; openJob: () => void; onUpload: (file: File) => void; onAgent: () => Promise<void> }) {
  const active = applications.filter((item) => !['Selected', 'Rejected'].includes(item.status))
  const interviews = applications.filter((item) => item.status === 'Interview').length
  const inProgress = Math.min(100, Math.round(((resumes.length > 0 ? 1 : 0) + (jobs.length > 0 ? 1 : 0) + (applications.length > 0 ? 1 : 0)) / 3 * 100))
  return <>
    <div className="welcome-row"><div><div className="eyebrow">YOUR JOB SEARCH, AT A GLANCE</div><h1>Good to see you, {user.email.split('@')[0]}<span className="wave">✳</span></h1><p className="muted">A little progress today can make a big difference tomorrow.</p></div><button className="button dark-button" onClick={onAgent}>✦ &nbsp;Run career check-in</button></div>
    <section className="hero-card"><div className="hero-copy"><span className="hero-kicker">YOUR NEXT MOVE</span><h2>Make room for<br />the right opportunity.</h2><p>Keep your story ready, your roles organized, and your next step clear.</p><button className="button hero-button" onClick={openJob}>Add an opportunity <span>→</span></button></div><div className="hero-orbit"><div className="orbit orbit-outer"/><div className="orbit orbit-inner"/><span className="orbit-star star-one">✦</span><span className="orbit-star star-two">✧</span><div className="orbit-center"><span>CP</span></div><div className="orbit-tag tag-top">Your experience</div><div className="orbit-tag tag-bottom">The right role</div></div><div className="hero-index">01 <i /> 03</div></section>
    <div className="stats-grid">
      <StatCard label="RESUMES READY" value={String(resumes.length).padStart(2, '0')} note={resumes.length ? 'Your story, in one place' : 'Add your first resume'} marker="R" tone="mint" onClick={() => setPage('resumes')} />
      <StatCard label="ROLES SAVED" value={String(jobs.length).padStart(2, '0')} note="Opportunities worth a look" marker="J" tone="lavender" onClick={() => setPage('jobs')} />
      <StatCard label="IN YOUR PIPELINE" value={String(active.length).padStart(2, '0')} note={`${interviews} ${interviews === 1 ? 'interview' : 'interviews'} on the horizon`} marker="↗" tone="peach" onClick={() => setPage('applications')} />
      <div className="progress-card"><div className="progress-head"><span>SEARCH SETUP</span><b>{inProgress}%</b></div><div className="progress-line"><i style={{ width: `${inProgress}%` }} /></div><p>{inProgress === 100 ? 'You have a great foundation.' : 'Build your foundation, one step at a time.'}</p><button onClick={() => setPage(resumes.length ? jobs.length ? 'applications' : 'jobs' : 'resumes')}>Continue setup <span>→</span></button></div>
    </div>
    <div className="content-grid"><section className="panel"><div className="panel-heading"><div><div className="eyebrow">RECENT OPPORTUNITIES</div><h3>Roles on your radar</h3></div><button className="text-button" onClick={() => setPage('jobs')}>View all <span>→</span></button></div>
      {jobs.length === 0 ? <EmptyState marker="JB" title="Your next role could be here" text="Save a job description to start seeing your opportunities in one place." action="Add your first opportunity" onClick={openJob} /> : <div className="recent-list">{jobs.slice(0, 4).map((job) => <div className="recent-job" key={job.id}><span className="company-monogram">{initials(job.company || job.title)}</span><div className="recent-job-main"><strong>{job.title}</strong><small>{job.company || 'Company not listed'} <span>·</span> {job.location || 'Location flexible'}</small></div><span className="date-quiet">{shortDate(job.created_at)}</span><button className="arrow-button" onClick={() => setPage('jobs')} aria-label={`View ${job.title}`}>↗</button></div>)}</div>}
      </section>
      <aside className="panel next-panel"><div className="eyebrow">A GOOD NEXT STEP</div><h3>{resumes.length ? 'Find the right fit.' : 'Start with your story.'}</h3><p>{resumes.length ? 'Compare a saved role with your resume and see where your experience connects.' : 'Upload a resume to get your career workspace started.'}</p>{resumes.length ? <button className="button primary" onClick={() => setPage('jobs')}>Explore your matches <span>→</span></button> : <label className="button primary upload-cta">Upload your resume <input type="file" accept=".pdf,.docx" onChange={(event) => event.target.files?.[0] && onUpload(event.target.files[0])} /></label>}<div className="step-list"><span className={resumes.length ? 'step done' : 'step'}>{resumes.length ? '✓' : '01'}</span><span className="step-copy"><strong>Get your resume ready</strong><small>{resumes.length ? 'You’re all set' : 'PDF or Word document'}</small></span><span className="step-chevron">›</span></div><div className="step-list"><span className={jobs.length ? 'step done' : 'step'}>{jobs.length ? '✓' : '02'}</span><span className="step-copy"><strong>Save a role to explore</strong><small>Keep interesting jobs close</small></span><span className="step-chevron">›</span></div></aside></div>
  </>
}

function StatCard({ label, value, note, marker, tone, onClick }: { label: string; value: string; note: string; marker: string; tone: string; onClick: () => void }) {
  return <button className="stat-card" onClick={onClick}><div className="stat-top"><span>{label}</span><span className={`stat-marker ${tone}`}>{marker}</span></div><strong className="stat-value">{value}</strong><small>{note}</small></button>
}

function Resumes({ resumes, busy, onUpload, onDelete }: { resumes: Resume[]; busy: boolean; onUpload: (file: File) => void; onDelete: (id: number) => void }) {
  return <>
    <PageIntro eyebrow="YOUR EXPERIENCE, ORGANIZED" title="My resumes" text="Keep the source of your career story close. Your files stay private to your account." action={<label className="button primary upload-cta">＋ Upload resume<input type="file" accept=".pdf,.docx" disabled={busy} onChange={(event) => event.target.files?.[0] && onUpload(event.target.files[0])} /></label>} />
    {resumes.length === 0 ? <EmptyPanel marker="RS" title="Your first resume belongs here" text="Upload a PDF or DOCX to get started. CareerPilot will organize the skills and experience it can read." /> : <div className="resume-grid">{resumes.map((resume) => <article className="resume-card" key={resume.id}><div className="resume-card-top"><span className="file-icon">PDF</span><button className="icon-button subtle" disabled={busy} onClick={() => onDelete(resume.id)} aria-label={`Delete ${resume.filename}`}>×</button></div><h3>{resume.filename}</h3><p className="muted">Added {shortDate(resume.uploaded_at)} <span>·</span> {resume.analysis.word_count.toLocaleString()} words</p><div className="skill-chips">{resume.analysis.skills.slice(0, 5).map((skill) => <span key={skill}>{skill}</span>)}{resume.analysis.skills.length > 5 && <span>+{resume.analysis.skills.length - 5}</span>}</div><div className="resume-card-foot"><span><i className="status-dot" />{resume.rag_chunk_count ? 'Ready for search' : 'Resume analyzed'}</span><span>{resume.analysis.experience.length} roles</span></div></article>)}</div>}
    <div className="notice-card"><span className="notice-icon">i</span><p>CareerPilot keeps your original resume facts intact when preparing tailored materials. Always review each draft before sending it.</p></div>
  </>
}

function Jobs({ jobs, resumes, applications, busy, onAdd, onEdit, onDelete, onMatch, onApply, onGenerate }: { jobs: Job[]; resumes: Resume[]; applications: Application[]; busy: boolean; onAdd: () => void; onEdit: (job: Job) => void; onDelete: (id: number) => void; onMatch: (resumeId: number, jobId: number) => void; onApply: (jobId: number) => void; onGenerate: (kind: 'resume' | 'cover-letter', resumeId: number, jobId: number, format: 'pdf' | 'docx') => void }) {
  const [resumeId, setResumeId] = useState(resumes[0]?.id ?? 0)
  useEffect(() => { if (!resumes.some((item) => item.id === resumeId)) setResumeId(resumes[0]?.id ?? 0) }, [resumes, resumeId])
  return <>
    <PageIntro eyebrow="OPPORTUNITIES WITH POTENTIAL" title="Job opportunities" text="Save roles that feel worth your time. Then see where your experience meets their needs." action={<button className="button primary" onClick={onAdd}>＋ Add opportunity</button>} />
    {jobs.length > 0 && resumes.length > 0 && <div className="toolbar-card"><div><strong>Compare with</strong><small>Choose the resume you want to use for matches and tailored drafts.</small></div><select value={resumeId} onChange={(event) => setResumeId(Number(event.target.value))}>{resumes.map((resume) => <option value={resume.id} key={resume.id}>{resume.filename}</option>)}</select></div>}
    {jobs.length === 0 ? <EmptyPanel marker="JB" title="Save the roles you’re considering" text="Add a job description to see its requirements, compare it with your experience, and prepare your application." action={<button className="button primary" onClick={onAdd}>Add an opportunity</button>} /> : <div className="job-list">{jobs.map((job) => {
      const tracked = applications.find((item) => item.job_id === job.id)
      return <article className="job-card" key={job.id}><div className="job-card-heading"><span className="company-monogram large">{initials(job.company || job.title)}</span><div className="job-title-block"><div className="job-company">{job.company || 'Company not listed'} <span>·</span> {job.location || 'Location flexible'}</div><h3>{job.title}</h3><small>Saved {shortDate(job.created_at)}</small></div><button className="icon-button subtle" onClick={() => onEdit(job)} disabled={busy} aria-label={`Edit ${job.title}`}>✎</button><button className="icon-button subtle" onClick={() => onDelete(job.id)} disabled={busy} aria-label="Delete job">×</button></div>
        <p className="job-description">{job.description.length > 260 ? `${job.description.slice(0, 260)}…` : job.description}</p><div className="skill-chips">{job.analysis.required_skills.slice(0, 6).map((skill) => <span key={skill}>{skill}</span>)}{job.analysis.required_skills.length > 6 && <span>+{job.analysis.required_skills.length - 6}</span>}</div>
        <div className="job-card-actions">{resumes.length > 0 && <button className="button outline" disabled={busy} onClick={() => onMatch(resumeId, job.id)}>↗ &nbsp;Compare resume</button>}{!tracked && <button className="button primary" disabled={busy} onClick={() => onApply(job.id)}>Save to tracker</button>}{tracked && <span className="tracked-pill">✓ In tracker · {tracked.status}</span>}
          {resumes.length > 0 && <div className="draft-actions"><button className="text-button" disabled={busy} onClick={() => onGenerate('resume', resumeId, job.id, 'pdf')}>Resume PDF ↓</button><button className="text-button" disabled={busy} onClick={() => onGenerate('cover-letter', resumeId, job.id, 'pdf')}>Cover letter ↓</button></div>}
        </div>
      </article>
    })}</div>}
  </>
}

function Applications({ applications, jobs, busy, onUpdate, onDelete }: { applications: Application[]; jobs: Job[]; busy: boolean; onUpdate: (id: number, status: Application['status']) => void; onDelete: (id: number) => void }) {
  return <>
    <PageIntro eyebrow="EVERY STEP COUNTS" title="Application tracker" text="A clear view of where each opportunity stands. Update the status as things move along." />
    <div className="pipeline-strip">{(['Saved', 'Applied', 'Assessment', 'Interview', 'Selected'] as const).map((status) => <div key={status}><span>{applications.filter((item) => item.status === status).length.toString().padStart(2, '0')}</span><small>{status}</small></div>)}<div className="pipeline-note">{applications.length} total {applications.length === 1 ? 'opportunity' : 'opportunities'}</div></div>
    {applications.length === 0 ? <EmptyPanel marker="AP" title="Your tracker is ready when you are" text="When a role looks promising, add it to your tracker to keep every next step in view." /> : <div className="table-wrap"><table className="applications-table"><thead><tr><th>OPPORTUNITY</th><th>STATUS</th><th>ADDED</th><th>NOTES</th><th /></tr></thead><tbody>{applications.map((item) => { const job = jobs.find((row) => row.id === item.job_id); return <tr key={item.id}><td><div className="table-role"><span className="company-monogram">{initials(job?.company || job?.title || 'JB')}</span><span><strong>{job?.title || 'Saved opportunity'}</strong><small>{job?.company || 'Company not listed'}</small></span></div></td><td><select className={`status-select status-${item.status.toLowerCase()}`} value={item.status} disabled={busy} onChange={(event) => onUpdate(item.id, event.target.value as Application['status'])}>{['Saved', 'Applied', 'Assessment', 'Interview', 'Selected', 'Rejected'].map((status) => <option key={status}>{status}</option>)}</select></td><td>{item.applied_date ? shortDate(item.applied_date) : shortDate(item.created_at)}</td><td className="notes-cell">{item.notes || '—'}</td><td><button className="icon-button subtle" aria-label="Remove application" disabled={busy} onClick={() => onDelete(item.id)}>×</button></td></tr> })}</tbody></table></div>}
  </>
}

function Preparation({ resumes, jobs, prep, busy, onGenerate }: { resumes: Resume[]; jobs: Job[]; prep: InterviewPreparation | null; busy: boolean; onGenerate: (resumeId: number, jobId: number) => void }) {
  const [resumeId, setResumeId] = useState(resumes[0]?.id ?? 0)
  const [jobId, setJobId] = useState(jobs[0]?.id ?? 0)
  useEffect(() => { if (!resumes.some((row) => row.id === resumeId)) setResumeId(resumes[0]?.id ?? 0) }, [resumes, resumeId])
  useEffect(() => { if (!jobs.some((row) => row.id === jobId)) setJobId(jobs[0]?.id ?? 0) }, [jobs, jobId])
  return <>
    <PageIntro eyebrow="WALK IN FEELING READY" title="Interview prep" text="Practice with questions shaped around the role and examples from your resume." />
    <div className="prep-controls panel"><div className="prep-select"><label className="field-label">Your resume<select value={resumeId} onChange={(event) => setResumeId(Number(event.target.value))}>{resumes.map((resume) => <option value={resume.id} key={resume.id}>{resume.filename}</option>)}</select></label><label className="field-label">Role to prepare for<select value={jobId} onChange={(event) => setJobId(Number(event.target.value))}>{jobs.map((job) => <option value={job.id} key={job.id}>{job.title} · {job.company || 'Company'}</option>)}</select></label><button className="button primary" disabled={busy || !resumeId || !jobId} onClick={() => onGenerate(resumeId, jobId)}>{busy ? 'Preparing…' : '✦ Build my practice set'}</button></div><small className="muted">Your answer guidance uses resume evidence. Add your own context and verify every detail before an interview.</small></div>
    {resumes.length === 0 || jobs.length === 0 ? <EmptyPanel marker="IP" title="Choose a resume and a role first" text="Add a resume and save a job description to create tailored interview practice." /> : !prep ? <div className="prep-placeholder"><span className="prep-illustration">✧</span><h3>A little practice can change the room.</h3><p>Choose a resume and role above to create a question set with answer guidance.</p></div> : <div className="question-list"><div className="result-banner"><div><span className="eyebrow">YOUR PRACTICE SET IS READY</span><h3>{prep.questions.length} questions to help you feel prepared</h3></div><span className="provider-chip">{prep.provider === 'gemini' ? 'AI assisted' : 'CareerPilot guided'}</span></div>{prep.questions.map((question, index) => <article className="question-card" key={`${index}-${question.question}`}><div className="question-number">{String(index + 1).padStart(2, '0')}</div><div className="question-content"><div className="question-meta"><span>{question.category}</span><span>·</span><span>{question.difficulty}</span></div><h3>{question.question}</h3><div className="answer-block"><strong>Think about</strong><p>{question.answer_guidance}</p></div>{question.resume_evidence.length > 0 && <div className="evidence-block"><strong>Your resume evidence</strong>{question.resume_evidence.map((evidence) => <p key={evidence}>“{evidence}”</p>)}</div>}<details><summary>Sample answer scaffold</summary><p>{question.sample_answer}</p></details></div></article>)}</div>}
  </>
}

function PageIntro({ eyebrow, title, text, action }: { eyebrow: string; title: string; text: string; action?: ReactNode }) {
  return <div className="page-intro"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p className="muted">{text}</p></div>{action}</div>
}

function EmptyPanel({ marker, title, text, action }: { marker: string; title: string; text: string; action?: ReactNode }) {
  return <div className="empty-panel"><span className="empty-marker">{marker}</span><h3>{title}</h3><p>{text}</p>{action}</div>
}

function EmptyState({ marker, title, text, action, onClick }: { marker: string; title: string; text: string; action: string; onClick: () => void }) {
  return <div className="empty-state"><span className="empty-marker">{marker}</span><div><strong>{title}</strong><p>{text}</p></div><button className="text-button" onClick={onClick}>{action} <span>→</span></button></div>
}

function JobDialog({ job, onClose, onSubmit, busy }: { job: Job | null; onClose: () => void; onSubmit: (value: { title: string; company: string; location: string; description: string }) => void; busy: boolean }) {
  const [title, setTitle] = useState(job?.title ?? ''); const [company, setCompany] = useState(job?.company ?? ''); const [location, setLocation] = useState(job?.location ?? ''); const [description, setDescription] = useState(job?.description ?? '')
  const submit = (event: FormEvent) => { event.preventDefault(); onSubmit({ title: title || 'Untitled role', company, location, description }) }
  return <div className="overlay" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><form className="modal" onSubmit={submit}><div className="modal-head"><div><span className="eyebrow">{job ? 'UPDATE OPPORTUNITY' : 'SAVE AN OPPORTUNITY'}</span><h2>{job ? 'Edit this opportunity' : 'Add a job to explore'}</h2></div><button type="button" className="icon-button" onClick={onClose}>×</button></div><label className="field-label">Role title<input value={title} onChange={(event) => setTitle(event.target.value)} required placeholder="e.g. Product Designer" /></label><div className="form-row"><label className="field-label">Company<input value={company} onChange={(event) => setCompany(event.target.value)} placeholder="Company name" /></label><label className="field-label">Location<input value={location} onChange={(event) => setLocation(event.target.value)} placeholder="Remote, city, or hybrid" /></label></div><label className="field-label">Job description<textarea value={description} onChange={(event) => setDescription(event.target.value)} minLength={30} maxLength={50000} required rows={7} placeholder="Paste the job description here — at least 30 characters." /><small>{description.length.toLocaleString()} / 50,000</small></label><div className="modal-actions"><button type="button" className="button outline" onClick={onClose}>Cancel</button><button className="button primary" disabled={busy || description.trim().length < 30}>{busy ? 'Saving…' : job ? 'Save changes' : 'Save opportunity'}</button></div></form></div>
}

function MatchDialog({ match, onClose }: { match: Match; onClose: () => void }) {
  return <div className="overlay" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><div className="modal match-modal"><div className="modal-head"><div><span className="eyebrow">A TRANSPARENT COMPARISON</span><h2>Your resume and this role</h2></div><button className="icon-button" onClick={onClose}>×</button></div><div className="match-score"><strong>{match.match_score}<small>%</small></strong><span>alignment estimate</span><div className="score-track"><i style={{ width: `${Math.max(0, Math.min(100, match.match_score))}%` }} /></div></div><div className="match-columns"><div><strong className="match-label">SKILLS THAT CONNECT</strong>{match.matching_skills.length ? <div className="skill-chips">{match.matching_skills.map((skill) => <span className="positive" key={skill}>{skill}</span>)}</div> : <p className="muted">No matching skills detected yet.</p>}</div><div><strong className="match-label">SKILLS TO EXPLORE</strong>{match.missing_skills.length ? <div className="skill-chips">{match.missing_skills.map((skill) => <span className="neutral" key={skill}>{skill}</span>)}</div> : <p className="muted">No gaps detected.</p>}</div></div><p className="match-caveat">{match.methodology} This is an estimate, not a hiring probability.</p><button className="button primary full" onClick={onClose}>Got it</button></div></div>
}

function initials(value: string) { return value.split(/[\s@._-]+/).filter(Boolean).slice(0, 2).map((part) => part[0]?.toUpperCase()).join('') || 'CP' }
function shortDate(value: string) { return new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric' }).format(new Date(value)) }

export default App
