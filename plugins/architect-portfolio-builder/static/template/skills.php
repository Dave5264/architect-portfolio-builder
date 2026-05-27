<?php
$GATE_TYPE = 'page';
$GATE_SLUG = 'skills';
require __DIR__ . '/access/gate.php';
?>
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Skills &mdash; [ARCHITECT_NAME], RA</title>
<meta name="description" content="Technology skills of [ARCHITECT_NAME], RA &mdash; Revit and BIM management, automation with Dynamo and Python, AI-assisted workflows, visualization, and network engineering.">
<link rel="icon" type="image/svg+xml" href="images/graphics/favicon.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="css/styles.css">
<link rel="stylesheet" href="css/styles-skills.css">
<?php if (!$has_access): ?>
<link rel="stylesheet" href="css/styles-access.css">
<?php endif; ?>
</head>
<body>

<header class="site-header">
  <div class="header-inner">
    <a href="index.html" class="wordmark">[ARCHITECT_NAME]<span class="ra">, RA</span></a>
    <nav class="primary-nav">
      <a href="index.html">Work</a>
      <a href="about.php">About</a>
      <a href="skills.php" class="active">Skills</a>
      <a href="contact.html">Contact</a>
    </nav>
  </div>
</header>

<main>
<div class="skills-wrap">

  <!-- TOP -->
  <section class="skills-top">
    <div class="skills-id">
      <div class="eyebrow">
        <span class="tick"></span>
        <span>Skills</span>
        <span>2026</span>
      </div>
      <h1>Architecture <span class="accent">at the intersection of design and technology</span>.</h1>
      <p class="lede">I work the full architectural lifecycle, and I&rsquo;ve spent the last decade making that work measurably faster and more reliable through <strong>BIM standards, automation, and AI-assisted delivery</strong>. This page goes deeper on the tooling side than the individual project pages can.</p>
    </div>
    <dl class="skills-meta">
      <div class="meta-row">
        <dt>Years</dt><dd>18+ in practice</dd>
        <dt>Role</dt><dd>Project Architect &middot; BIM Manager</dd>
        <dt>Primary stack</dt><dd class="accent">Revit &middot; Dynamo &middot; Python &middot; MCP</dd>
        <dt>Credentials</dt><dd>RA &middot; LEED&nbsp;AP &middot; PMP &middot; ACP &middot; CDT</dd>
        <dt>Adjacent</dt><dd>[NETWORK_DEGREE] (Magna Cum Laude)</dd>
      </div>
    </dl>
  </section>

<?php if ($has_access): ?>

  <!-- 01 BIM & MODELING -->
  <section class="skills-section">
    <div class="skills-section-head">
      <span class="num">01</span>
      <h2>BIM &amp; Modeling</h2>
      <span class="meta">Production &amp; standards</span>
    </div>
    <div class="skill-group">
      <div class="prose">
        <p>Revit is the central tool of my practice. I&rsquo;ve run it as a production architect on multifamily, industrial, civic, and senior-living projects, and as a <strong>firm-wide BIM Manager</strong> setting standards, templates, and execution plans for internal teams and consultants.</p>
        <p>My focus is <strong>model health and document reliability</strong>: clean parameter strategies, families that scale, view templates and filters that hold up under coordination pressure, and clear handoff conventions for structural, MEP, and contractor partners. I treat the model as the single source of truth and the drawings as a view of it &mdash; not the other way around.</p>
        <p>Autodesk Certified Professional in Revit for Architectural Design (2021), and I&rsquo;ve passed LinkedIn&rsquo;s Revit skill assessment.</p>
      </div>
      <div class="skill-stack">
        <div class="stack-block">
          <span class="stack-label">Modeling</span>
          <div class="chip-row">
            <span class="chip lead">Revit</span>
            <span class="chip">Family creation</span>
            <span class="chip">Templates &amp; standards</span>
            <span class="chip">View filters</span>
            <span class="chip">Shared parameters</span>
            <span class="chip">Phasing &amp; design options</span>
            <span class="chip">Worksharing</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Coordination</span>
          <div class="chip-row">
            <span class="chip">Navisworks</span>
            <span class="chip">Clash detection</span>
            <span class="chip">Autodesk Construction Cloud</span>
            <span class="chip">BIM 360</span>
            <span class="chip">IFC workflows</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Documentation</span>
          <div class="chip-row">
            <span class="chip">Bluebeam</span>
            <span class="chip">AutoCAD Architecture</span>
            <span class="chip">PDF markup &amp; tools</span>
          </div>
        </div>
      </div>

      <div class="skill-callout">
        <span class="label">What &ldquo;BIM standards&rdquo; means in practice</span>
        <p>The deliverable side of a BIM Manager role is concrete and usually invisible to the rest of the firm when it&rsquo;s working well. Representative work I take ownership of:</p>
        <ul>
          <li><strong>Project templates</strong> &mdash; one per project type (multifamily, industrial, senior living), with view templates, sheet conventions, shared parameters, and tag families pre-loaded so a new project starts at hour one, not hour forty.</li>
          <li><strong>Family content libraries</strong> &mdash; curated, parametric, and consistently named. New families go through a QC pass before they enter the shared library; deprecated families are flagged.</li>
          <li><strong>BIM Execution Plans</strong> &mdash; per-project documents covering federation strategy, model element responsibility, file exchange cadence, and clash workflows with structural, MEP, civil, and contractor partners.</li>
          <li><strong>Model health metrics</strong> &mdash; file size, warning count, view count, link health checked on a regular cadence. Triaged with the team before issues compound into a missed deadline.</li>
        </ul>
      </div>
    </div>
  </section>

  <!-- 02 AUTOMATION & SCRIPTING -->
  <section class="skills-section">
    <div class="skills-section-head">
      <span class="num">02</span>
      <h2>Automation &amp; Scripting</h2>
      <span class="meta">Doing more with the model</span>
    </div>
    <div class="skill-group">
      <div class="prose">
        <p>The interesting part of BIM is everything you build <em>around</em> the model. I&rsquo;ve written <strong>Dynamo, Python, and VBA</strong> tooling to handle the work that humans shouldn&rsquo;t be doing twice &mdash; mass renumbering, sheet generation, parameter sync between Revit and Excel, custom QA/QC checks, and model-based estimating tools.</p>
        <p>The goal is always <strong>predictable, repeatable output</strong>: catch model issues at the source, surface inconsistencies before they reach a PDF, and free up the team to focus on the design decisions only they can make.</p>
        <p>I also studied <strong>Python and Database Design</strong> formally as part of my Network Engineering AAS &mdash; the same data-shape thinking carries directly into how I structure Revit project information.</p>
      </div>
      <div class="skill-stack">
        <div class="stack-block">
          <span class="stack-label">Visual scripting</span>
          <div class="chip-row">
            <span class="chip lead">Dynamo</span>
            <span class="chip">Dynamo Player</span>
            <span class="chip">Custom nodes</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Code</span>
          <div class="chip-row">
            <span class="chip lead">Python</span>
            <span class="chip">VBA</span>
            <span class="chip">pyRevit (exploring)</span>
            <span class="chip">Revit API basics</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Common targets</span>
          <div class="chip-row">
            <span class="chip muted">Sheet &amp; view automation</span>
            <span class="chip muted">Schedule export / import</span>
            <span class="chip muted">Parameter audits</span>
            <span class="chip muted">Family content QA</span>
          </div>
        </div>
      </div>

      <div class="skill-example">
        <div class="skill-example-head">
          <span class="label">Sample</span>
          <span class="title">Parameter audit &mdash; flag rooms missing a Department value</span>
          <span class="meta">Python &middot; Revit API via pyRevit</span>
        </div>
        <div class="skill-example-body">
          <p>A small audit pattern I lean on often: walk a category, surface every element whose data is incomplete, write a CSV the team can act on before the next coordination push. The shape stays the same whether the target is rooms, doors, windows, or any keynote-driven set.</p>
<pre><span class="c"># Flag rooms with a missing Department value and write a CSV for the team.</span>
<span class="k">from</span> Autodesk.Revit.DB <span class="k">import</span> FilteredElementCollector, BuiltInCategory
<span class="k">import</span> csv, os

doc      = __revit__.ActiveUIDocument.Document
rooms    = FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Rooms).ToElements()
missing  = [r <span class="k">for</span> r <span class="k">in</span> rooms <span class="k">if</span> <span class="k">not</span> (r.LookupParameter(<span class="s">"Department"</span>) <span class="k">and</span>
                                          r.LookupParameter(<span class="s">"Department"</span>).AsString())]

out = os.path.join(os.path.expanduser(<span class="s">"~"</span>), <span class="s">"rooms_missing_department.csv"</span>)
<span class="k">with</span> open(out, <span class="s">"w"</span>, newline=<span class="s">""</span>) <span class="k">as</span> f:
    w = csv.writer(f)
    w.writerow([<span class="s">"ElementId"</span>, <span class="s">"Number"</span>, <span class="s">"Name"</span>, <span class="s">"Level"</span>])
    <span class="k">for</span> r <span class="k">in</span> missing:
        w.writerow([
            r.Id.IntegerValue,
            r.LookupParameter(<span class="s">"Number"</span>).AsString(),
            r.LookupParameter(<span class="s">"Name"</span>).AsString(),
            doc.GetElement(r.LevelId).Name,
        ])

<span class="n">print</span>(<span class="s">"Flagged {} rooms &rarr; {}"</span>.format(len(missing), out))</pre>
          <p class="caption">Same pattern in Dynamo with a Python script node or a chain of <span class="n">All Elements of Category &rarr; Element.GetParameterValueByName &rarr; List.FilterByBoolMask</span>. Either way the value isn&rsquo;t the script &mdash; it&rsquo;s the team trusting that the model is being checked.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- 03 AI-ASSISTED DELIVERY -->
  <section class="skills-section">
    <div class="skills-section-head">
      <span class="num">03</span>
      <h2>AI-Assisted Delivery</h2>
      <span class="meta">Active research</span>
    </div>
    <div class="skill-group">
      <div class="prose">
        <p>I&rsquo;m actively integrating <strong>Claude, ChatGPT, and other AI-assisted workflows</strong> into the way I research, analyze, and improve project delivery. The interesting frontier right now is <strong>Claude + Revit over an MCP connection</strong> &mdash; using a reasoning model as an active collaborator on the model itself.</p>
        <p>Concretely, I&rsquo;m exploring AI for: <span class="accent">automating BIM production</span> (placing families, generating sheets, batch annotation), <span class="accent">QA/QC</span> (spotting parameter inconsistencies, missing tags, off-pattern naming), and <span class="accent">code &amp; spec research</span> (synthesizing requirements across IBC, AHJ amendments, and project standards).</p>
        <p>The goal isn&rsquo;t to replace architectural judgment &mdash; it&rsquo;s to <strong>catch issues earlier, reduce rework, improve coordination, and give teams more confidence in the quality of their drawings</strong>. I think the firms that figure out this layer carefully over the next few years will pull ahead measurably.</p>
      </div>
      <div class="skill-stack">
        <div class="stack-block">
          <span class="stack-label">Models &amp; platforms</span>
          <div class="chip-row">
            <span class="chip lead">Claude</span>
            <span class="chip">ChatGPT</span>
            <span class="chip">Claude Code</span>
            <span class="chip">Cowork</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Integration</span>
          <div class="chip-row">
            <span class="chip lead">MCP (Model Context Protocol)</span>
            <span class="chip">Revit MCP server</span>
            <span class="chip">Custom tooling</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Current use-cases</span>
          <div class="chip-row">
            <span class="chip muted">Drawing QA/QC</span>
            <span class="chip muted">Code research synthesis</span>
            <span class="chip muted">Spec drafting</span>
            <span class="chip muted">Rendering enhancement</span>
            <span class="chip muted">Project documentation</span>
          </div>
        </div>
      </div>

      <div class="skill-example">
        <div class="skill-example-head">
          <span class="label">Sample workflow</span>
          <span class="title">Claude + Revit via MCP &mdash; mid-DD coordination pass</span>
          <span class="meta">Reasoning model as a second set of eyes on the model</span>
        </div>
        <div class="skill-example-body">
          <p>An MCP server exposes Revit as a set of tools a reasoning model can call. The model can query the active model, run targeted checks, and propose changes; I confirm and execute. A typical mid-DD pass:</p>
<pre><span class="c"># Me, in chat:</span>
<span class="s">&gt; Pull every door on Level 02 with a fire rating tag inconsistent
&gt; with its host wall&rsquo;s rating, and show me the count by wall type.</span>

<span class="c"># Claude, via the Revit MCP server:</span>
<span class="n">[tool: query_model]</span>  level=<span class="s">"Level 02"</span> category=<span class="s">"Doors"</span>
<span class="n">[tool: get_element_data]</span> param=<span class="s">"Fire Rating"</span> include_host=<span class="k">True</span>
<span class="n">[tool: query_model]</span>  category=<span class="s">"Walls"</span> param=<span class="s">"Fire Rating"</span>

<span class="s">&gt; 14 doors on Level 02 have a fire rating that doesn&rsquo;t match their
&gt; host wall. Breakdown by wall type:
&gt;   2-HR Shaft        : 6  (doors tagged 60 min)
&gt;   1-HR Corridor     : 5  (doors tagged 20 min)
&gt;   1-HR Demising     : 3  (doors untagged)
&gt;
&gt; Want me to (a) list element IDs, (b) push corrected values back
&gt; via the API, or (c) export a punch list for the team to review?</span>

<span class="c"># Me:</span>
<span class="s">&gt; (c) &mdash; export the punch list. I&rsquo;ll review before any model edits.</span></pre>
          <p class="caption">The discipline is the same one that makes a junior staff member useful: the model can <em>propose</em>, but a licensed person reviews and approves before anything in the actual project file changes. The win is speed and consistency on checks that humans skip when the deadline tightens.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- 04 VISUALIZATION -->
  <section class="skills-section">
    <div class="skills-section-head">
      <span class="num">04</span>
      <h2>Visualization</h2>
      <span class="meta">From founder of [FIRM_2]</span>
    </div>
    <div class="skill-group">
      <div class="prose">
        <p>I founded and ran <strong>[FIRM_2]</strong> from 2010 to 2015 &mdash; a visualization studio serving developers and home builders. That work informs how I think about images as decision-making tools today: a rendering is useful when it answers a question a client or city is about to ask, and forgettable when it doesn&rsquo;t.</p>
        <p>I still produce visuals on most of my projects &mdash; real-time <strong>Enscape and Twinmotion</strong> walkthroughs for design coordination and client review, photoreal stills when the project warrants the effort, and quick diagrams when an idea needs to land on the first try.</p>
      </div>
      <div class="skill-stack">
        <div class="stack-block">
          <span class="stack-label">Real-time</span>
          <div class="chip-row">
            <span class="chip lead">Enscape</span>
            <span class="chip">Twinmotion</span>
            <span class="chip">VR walkthroughs</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Photorealistic</span>
          <div class="chip-row">
            <span class="chip">3ds Max</span>
            <span class="chip">V-Ray</span>
            <span class="chip">SketchUp</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Post &amp; graphics</span>
          <div class="chip-row">
            <span class="chip">Photoshop</span>
            <span class="chip">Illustrator</span>
            <span class="chip">InDesign</span>
            <span class="chip">Premiere</span>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- 05 ADJACENT — NETWORK ENGINEERING -->
  <section class="skills-section">
    <div class="skills-section-head">
      <span class="num">05</span>
      <h2>Adjacent &mdash; Network Engineering</h2>
      <span class="meta">2020 &mdash; 2023</span>
    </div>
    <div class="skill-group">
      <div class="prose">
        <p>Between 2020 and 2023 I completed an <strong>AAS in Network Engineering (Infrastructure Focus)</strong> &mdash; Magna Cum Laude, [GPA] &mdash; while practicing architecture full-time. It started as personal curiosity and turned out to be one of the more useful career decisions I&rsquo;ve made.</p>
        <p>Network engineering teaches a discipline that architecture often lacks: <strong>systems thinking, structured troubleshooting, and a precise vocabulary for how data moves between machines</strong>. That carries directly into BIM coordination &mdash; model federation, cloud worksharing, performance bottlenecks, and the question of why a Revit model gets slow at 700 MB and what to do about it.</p>
        <p>It also makes me a more credible partner to IT and AV consultants on the projects I lead, and a more confident user of the AI and automation tools above.</p>
      </div>
      <div class="skill-stack">
        <div class="stack-block">
          <span class="stack-label">Credentials</span>
          <div class="chip-row">
            <span class="chip lead">[IT_CERT_1]</span>
            <span class="chip lead">[IT_CERT_2]</span>
            <span class="chip">[IT_CERT_3]</span>
          </div>
        </div>
        <div class="stack-block">
          <span class="stack-label">Coursework areas</span>
          <div class="chip-row">
            <span class="chip">Switching &amp; routing</span>
            <span class="chip">Wireless</span>
            <span class="chip">Security appliances</span>
            <span class="chip">Virtualization</span>
            <span class="chip">Database design</span>
            <span class="chip">Python</span>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- 06 CREDENTIALS SUMMARY -->
  <section class="skills-section">
    <div class="skills-section-head">
      <span class="num">06</span>
      <h2>Credentials</h2>
      <span class="meta">Active certifications</span>
    </div>
    <div class="s-cred-grid">
      <div class="s-cred">
        <div>
          <span class="label">Registration</span>
          <div class="name">Registered Architect</div>
          <div class="issuer">State of Arizona &middot; #[LICENSE_NUMBER]</div>
        </div>
        <div class="meta">Dec 2024<br>&mdash;<br>Dec 2027</div>
      </div>
      <div class="s-cred">
        <div>
          <span class="label">BIM</span>
          <div class="name">Autodesk Certified Professional &mdash; Revit for Architectural Design</div>
          <div class="issuer">Autodesk</div>
        </div>
        <div class="meta">Jan 2021<br>&mdash;<br>Mar 2027</div>
      </div>
      <div class="s-cred">
        <div>
          <span class="label">Sustainability</span>
          <div class="name">LEED AP Building Design + Construction</div>
          <div class="issuer">USGBC &middot; #[LEED_CREDENTIAL_ID]</div>
        </div>
        <div class="meta">Oct 2021<br>&mdash;<br>Oct 2027</div>
      </div>
      <div class="s-cred">
        <div>
          <span class="label">Project Management</span>
          <div class="name">Project Management Professional (PMP)</div>
          <div class="issuer">Project Management Institute &middot; #[PMP_ID]</div>
        </div>
        <div class="meta">Oct 2019<br>&mdash;<br>Oct 2028</div>
      </div>
      <div class="s-cred">
        <div>
          <span class="label">Construction Documents</span>
          <div class="name">CSI Construction Documents Technologist (CDT)</div>
          <div class="issuer">Construction Specifications Institute</div>
        </div>
        <div class="meta">Jan 2026<br>&mdash;<br>Jan 2029</div>
      </div>
      <div class="s-cred">
        <div>
          <span class="label">Networking &amp; Security</span>
          <div class="name">[IT_CERT_1], Security+, Project+</div>
          <div class="issuer">CompTIA</div>
        </div>
        <div class="meta">2020 &mdash; 2027</div>
      </div>
    </div>
  </section>

  <!-- BOTTOM CTA -->
  <section class="skills-cta">
    <div class="cta-text">
      <h3>Looking for the full work history or a copy of the resume?</h3>
      <p>The About page covers my career arc. For a PDF resume or a deeper conversation about how any of this applies to your project, the contact form is the quickest path.</p>
    </div>
    <div class="cta-actions">
      <a class="cta-link" href="about.php">About &rarr;</a>
      <a class="cta-link" href="contact.html">Get in touch &rarr;</a>
    </div>
  </section>

<?php elseif ($access_state === 'expired'): ?>

  <section class="skills-section">
    <div class="gated-card expired">
      <div class="eyebrow">Access expired</div>
      <h2>Your access has expired.</h2>
      <p>The link that unlocked the full skills detail — BIM &amp; modeling, automation, AI-assisted delivery, visualization, networking, and credentials — is no longer valid. Renewal is usually granted within a day.</p>
      <div class="access-actions">
        <a href="/access/request.php?renew=1" class="btn-primary">Request renewed access</a>
        <a href="/index.html" class="btn-secondary">Back to the landing page</a>
      </div>
    </div>
  </section>

<?php else: ?>

  <section class="skills-section">
    <div class="gated-card">
      <div class="eyebrow">Gated content</div>
      <h2>The full Skills page is by request.</h2>
      <p>The deeper sections — BIM &amp; modeling standards, automation with Dynamo / Python / VBA, AI-assisted delivery patterns, visualization, network engineering, and credentials — are visible to viewers I’ve approved.</p>
      <div class="access-actions">
        <a href="/access/request.php" class="btn-primary">Request access</a>
        <a href="https://linkedin.com/in/[architect-linkedin]" target="_blank" rel="noopener" class="btn-secondary">linkedin.com/in/[architect-linkedin]</a>
      </div>
    </div>
  </section>

<?php endif; ?>

</div>
</main>

<!-- FOOTER -->
<footer class="site-footer">
  <div class="footer-bar">
    <span>&copy; 2026 [ARCHITECT_NAME], RA</span>
    <span class="footer-meta">[CITY_BASE], [STATE] &nbsp;&middot;&nbsp; [architect-domain.tld]</span>
  </div>
</footer>

</body>
</html>
