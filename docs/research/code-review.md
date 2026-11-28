# Code review: what the research says

Design input for **storybook**: a way to show a merge request to its reviewer as a picture book. Researched 2026-11-27.

How to read this file: every claim links to its source. "Verified" means I read the paper itself (or the official page) and found the claim there. Anything I could not check is marked **not verified**. Preprints (arXiv, not yet peer reviewed) are marked **preprint**.

## Summary: the strongest findings

- **Understanding is the main problem in review, not finding bugs.** At Microsoft, reviewers named understanding the change as their main challenge. Defects were only about one-eighth of review comments ([Bacchelli & Bird 2013](#src-bacchelli)).
- **Review finds few deep bugs.** Most issues found are about maintainability (75% in [Mäntylä & Lassenius 2009](#src-mantyla)). Only about 15% of comments point at a possible defect ([Czerwonka et al. 2015](#src-czerwonka)).
- **The hardest information to get is risk, not rationale.** Whether the change breaks code elsewhere was the need that was both important and hard to get. Rationale was rated most important, but easy to get *when the description is good* ([Tao et al. 2012](#src-tao)). The common claim that rationale is the hardest is **wrong**.
- **Size, description, and a clean commit history make a change reviewable** ([Ram et al. 2018](#src-ram)). Small changes are reviewed more effectively ([Baum et al. 2019](#src-baum2019)).
- **Order matters.** Files shown later get fewer comments. In an experiment, a defect in the last file had 64% lower odds of being found than in the first file ([Fregnan et al. 2022](#src-fregnan)). A good order mostly means *grouping related parts together* and *showing information before it is needed* ([Baum et al. 2017](#src-baum2017)).
- **Speed kills detection.** Reviewing at 200 lines per hour or slower found more defects ([Kemerer & Paulk 2009](#src-kemerer)).
- **AI reviews steer attention.** When reviewers start from an LLM review, they focus on the spots it flagged and do not find more serious issues ([Tufano et al. 2025](#src-tufano)). People using AI assistants wrote less secure code and felt more confident about it ([Perry et al. 2023](#src-perry)).

---

## 1. What information do reviewers need? Which is hardest to get?

**Understanding is the central task.** Bacchelli & Bird observed, interviewed and surveyed Microsoft developers. They found "code and change understanding is the key aspect of code reviewing", and that tools did not meet most understanding needs. One senior developer said the most difficult thing is understanding the reason for the change. Reviewers who already know the code give deeper, more conceptual comments. ([Bacchelli & Bird 2013](#src-bacchelli), verified)

**Seven information needs** (from 900 review comments in three open-source projects) ([Pascarella et al. 2018](#src-pascarella), verified):

1. Suitability of an alternative solution
2. Correct understanding (is my reading of the change right?)
3. Rationale (why was it done this way?)
4. Code context (how does this fit with the rest, how are new methods and variables used?)
5. Necessity (is this part needed, or can it be removed or simplified?)
6. Specialized expertise (I need someone who knows this area)
7. Splittable (should this be a separate change?)

The most common needs were (1) alternatives and (2) correct understanding. These needs got answers within a median of seven hours, so each open question costs a lot of waiting time.

**Which is hardest?** Tao et al. surveyed 180 Microsoft engineers on 15 information needs ([Tao et al. 2012](#src-tao), verified):

- Rationale is rated **most important**: "the rationale of a change is regarded as the most important information".
- But rationale is one of the **easiest** to get, *if* the change description is informative. This surprised the authors.
- The need that is both important and hard to get is **risk**: will this change break code somewhere else? Next come **completeness**, **design**, **consistency** and **correctness**.
- **Composite changes** (a bug fix mixed with refactoring or a feature) are hard to understand. Engineers wanted a way to split them into sub-changes.

Correction to the brief: Tao et al. do **not** say rationale is the hardest. They say it is the most important and, given a good description, easy. Risk and completeness are the hard ones.

**Google's view.** A change description must say *what* changes and *why*, give context, and mention any shortcomings of the approach ([Google eng-practices: CL descriptions](#src-google-desc), verified). Google introduced review mainly to make code easier to understand and maintain, not mainly to catch bugs ([Sadowski et al. 2018](#src-sadowski), verified).

---

## 2. What makes a change easy to review?

**Three main factors: size, description, commit history.** Ram et al. combined a literature review, interviews with 10 developers, and ratings of 98 real changes by 35 developers. They found three main factors: code churn (size), change description, and commit history. Composite changes and messy commit histories made review harder. Most interviewees did not see included tests as important for reviewability. ([Ram et al. 2018](#src-ram), verified)

**Size.**
- Review effectiveness was significantly higher for small changes, in a controlled experiment with 50 participants ([Baum et al. 2019](#src-baum2019), verified).
- The more files in a change, the smaller the share of useful comments ([Bosu et al. 2015](#src-bosu), verified from the abstract). Czerwonka et al. say this drop becomes noticeable from about 20 changed files ([Czerwonka et al. 2015](#src-czerwonka), verified).
- At Google the median change touches 24 lines; over 35% touch one file; about 90% touch fewer than 10 files. Review comments per change rise with size, up to about 12.5 comments for changes of about 1,250 lines ([Sadowski et al. 2018](#src-sadowski), verified).
- Google's guide: one self-contained change, with its tests. About 100 lines is usually fine; about 1,000 lines is usually too large. Keep refactoring separate from feature or bug-fix changes. Ways to split: stacking, by file group, horizontal (by layer), vertical (by feature slice) ([Google eng-practices: small CLs](#src-google-small), verified).
- SmartBear says to review at most 200–400 lines at a time, based on a study of a Cisco team ([SmartBear](#src-smartbear), vendor claim; see section 3).

**Description quality.** A good description is the thing that makes rationale easy ([Tao et al. 2012](#src-tao)). It is one of the three main reviewability factors ([Ram et al. 2018](#src-ram)). Some reviewers start by reading the description closely, others jump straight into a file ([Bacchelli & Bird 2013](#src-bacchelli)).

**Author guidance.** SmartBear advises authors to annotate their code before review, because annotations guide the reviewer through the change ([SmartBear](#src-smartbear), vendor claim, not independently verified).

**Cognitive load and strategies.** Working memory capacity was moderately linked to finding *delocalized* defects (bugs that only show up when you combine code from several places), and hardly linked to other defect types ([Baum et al. 2019](#src-baum2019), verified). This suggests that bugs spread across files are the ones that overload reviewers.

**Tests.** In "test-driven code review" (reading tests first), reviewers found the same share of production-code defects, more test-code defects, and fewer maintainability issues in production code. Most developers preferred to read production code first ([Spadini et al. 2019](#src-spadini), verified from the official abstract).

---

## 3. Does review find defects? What predicts finding them?

**Review mostly brings understanding, not bug catching.**
- At Microsoft, finding defects is the top *expected* reason for review, but defect comments were only about one-eighth of the sample. The most common category was code improvements (29%). Review also brings knowledge transfer, team awareness and alternative solutions ([Bacchelli & Bird 2013](#src-bacchelli), verified).
- "Only about 15% of comments provided by reviewers indicate a possible defect", and at least 50% are about long-term maintainability ([Czerwonka et al. 2015](#src-czerwonka), verified).
- 75% of defects found in review do not change visible behaviour. They affect evolvability (ease of understanding and changing the code) ([Mäntylä & Lassenius 2009](#src-mantyla), verified from the author's page).
- At Google, review is also a teaching tool. Comments per change go down as developers gain tenure, and the number of files they have seen goes up ([Sadowski et al. 2018](#src-sadowski), verified).

**But review still matters for quality.** In Qt, VTK and ITK, components with low review coverage or low review participation had more post-release defects (up to 2 and 5 extra defects) ([McIntosh et al. 2014](#src-mcintosh), verified from the abstract).

**What predicts finding defects:**

| Factor | Finding | Source |
|---|---|---|
| Review speed | Reviewing at ≤200 lines/hour was effective. Review rate stayed significant after controlling for developer ability. | [Kemerer & Paulk 2009](#src-kemerer) (verified from abstract) |
| Speed and size (vendor) | Defect density drops sharply above 500 lines/hour. 200–400 lines over 60–90 minutes "should yield" 70–90% defect discovery. | [SmartBear](#src-smartbear) (vendor; original Cisco data in a gated e-book, **not verified**) |
| Change size | Smaller changes, higher effectiveness. | [Baum et al. 2019](#src-baum2019) |
| Number of files | More files, fewer useful comments. | [Bosu et al. 2015](#src-bosu), [Czerwonka et al. 2015](#src-czerwonka) |
| Reviewer familiarity | Owners of the code give deeper, more subtle comments. Useful comments rise sharply in a reviewer's first year. | [Bacchelli & Bird 2013](#src-bacchelli), [Bosu et al. 2015](#src-bosu) |
| Working memory | Linked to finding delocalized defects only. | [Baum et al. 2019](#src-baum2019) |
| Checklists / explicit strategy | Mixed. A guided checklist helped on a simple review; a plain checklist helped on a complex one. No strong overall link between guidance and performance. Participants were mostly novices. | [Gonçalves et al. 2022](#src-goncalves) (verified from abstract) |
| File position | Later files get less attention (see section 4). | [Fregnan et al. 2022](#src-fregnan) |

About the SmartBear/Cisco numbers: the study covered 2,500 reviews of 3.2 million lines over 10 months ([SmartBear Cisco case study](#src-smartbear-cisco)). The detailed numbers come from SmartBear's own web page and e-book. SmartBear sells review tools, and the study is not peer reviewed. The "60–90 minutes" appears on the SmartBear page as part of the 70–90% claim. I could not check the original e-book chapter (it is behind a sign-up form). Treat these as practitioner guidance, not as research.

---

## 4. Effect of file order on reviewer attention

**Position bias is real.**
- Fregnan et al. mined 219,476 pull requests from 138 Java projects. Files shown earlier got more comments than files shown later, even after controlling for other factors. In an experiment with 106 participants, one defect type was not affected by position. For the other, participants had "64% lower odds to identify it when its file is last" ([Fregnan et al. 2022](#src-fregnan), verified). Correct author list: Fregnan, Braz, D'Ambros, Çalikli, Bacchelli. Venue: ESEC/FSE 2022.
- The same pattern showed up at JetBrains (IntelliJ IDEA). Ordering by diff size placed problem files higher than alphabetical order ([Bagirov et al. 2023](#src-bagirov), preprint).
- In 44.6% of 23,241 GitHub pull requests, reviewers commented in a non-alphabetical order, for example largest diff first, files that match the title first, or tests first ([Bouraffa et al. 2025](#src-bouraffa), preprint).
- In 330,343 pull requests, each extra file cut the odds of a file getting any comment by about 8.7%. Later files had slightly higher rates of hidden bugs ([Rahman et al. 2026](#src-rahman), preprint; effects are modest).

**What a good order looks like.** Baum et al. built a theory from interviews, a survey (201 respondents) and tool logs ([Baum et al. 2017](#src-baum2017), verified). Their main result: "an optimal order is mainly an optimal grouping of the change parts by relatedness". Their principles:

1. Group related change parts as closely as possible.
2. Provide information before it is needed.
3. If 1 and 2 conflict, prefer grouping.
4. Closely related parts form chunks.
5. Best of all: related parts visible on the screen *at the same time*.
6. Use rules the reviewer can understand, and make the grouping explicit.

Relations that count as "related": data flow, call flow, class hierarchy, declare-and-use, similarity, logical dependency, development flow. Two more details matter for storybook:

- 85% of survey respondents preferred going **bottom-up** along the call flow (callee before caller), because it gives information before it is needed.
- Some reviewers liked to **end with an overview**, for example a test case that puts it all together. Some liked to see the most important or defect-prone parts early.

**But the effect on efficiency is not proven.** A later experiment could not reliably show that the order of change parts affects review efficiency ([Baum et al. 2019](#src-baum2019), verified). Google's guide says to read the description first, then "Look at the most important part of the change first.", then the rest in a logical order ([Google eng-practices: navigating a CL](#src-google-nav), verified).

---

## 5. Reviewing AI-generated code, and AI-assisted review (2023–2026)

Only studies I found and checked are listed. Many are preprints.

**Reviewing code written by AI or agents**
- **Claude Code pull requests.** 567 pull requests in 157 open-source projects: 83.8% were merged; 54.9% of those were merged without changes, and the rest needed more work, often for bug fixes, docs and project standards ([Watanabe et al. 2025](#src-watanabe), preprint, verified from abstract).
- **AIDev dataset.** Over 456,000 pull requests from five agents. Agent pull requests are accepted less often than human ones, and are structurally simpler ([Li et al. 2025](#src-li), preprint, verified from abstract). An expanded version reports 932,791 agent pull requests ([Li et al. 2026](#src-li2026), preprint; I checked only the search listing, **not verified** in detail).
- **Reviewers point outside the change.** About 6.5% of inline comments on agent pull requests name existing code outside the diff, rising with repository size. Human pull requests show the same pattern ([Farrag 2026](#src-farrag), preprint).
- **Do people notice AI code?** Without being told, developers often did not notice that code came from an LLM. When told, they checked more and performed better, but felt more cognitive load (28 participants, eye tracking) ([Tang et al. 2024](#src-tang), preprint).
- **Plausible but wrong.** People with an AI assistant wrote less secure code, and were *more* likely to believe it was secure ([Perry et al. 2023](#src-perry), verified). In a related study (not code review, but reading AI answers): 52% of ChatGPT answers to programming questions had incorrect information, and users missed the errors 39% of the time ([Kabir et al. 2024](#src-kabir), verified from abstract).

**AI-assisted review**
- **Anchoring.** 29 professional developers reviewed code with or without an LLM-generated review. Those with the LLM review kept most of its issues, focused on the locations it flagged, found more low-severity but *not* more high-severity issues, saved no time, and did not feel more confident ([Tufano et al. 2025](#src-tufano), ICSE 2025, verified from abstract and conference page).
- **Industry tool (Qodo-based) at Beko.** 73.8% of bot comments were resolved, but average pull request closure time rose from 5h52m to 8h20m. Developers reported faulty and irrelevant comments ([Cihan et al. 2025](#src-cihan), ICSE-SEIP 2025, verified from abstract).
- **Atlassian RovoDev.** 38.7% of generated comments led to code changes; median pull request cycle time dropped 30.8%; human-written comments dropped 35.6% ([Tantithamthavorn et al. 2026](#src-rovodev), ICSE-SEIP 2026, verified from abstract).
- **Google.** Authors resolve 7.5% of all reviewer comments by applying an ML-suggested edit ([Frömmgen et al. 2024](#src-frommgen), ICSE-SEIP 2024; **verified only via search summary of the abstract**, I did not open the paper).

**Gap:** I found no study that tests a narrative or "guided tour" presentation of an AI-written change. Storybook would be testing something new.

---

## 6. Implications for storybook

See the table at the end ("Implications for storybook").

---

## Citation check (the brief's list)

| Citation in the brief | Result |
|---|---|
| Bacchelli & Bird 2013, ICSE | **Correct.** Understanding is the main challenge; defects fewer than expected (about 1/8 of comments). |
| Tao et al. 2012, FSE, "rationale most needed and hardest" | **Half wrong.** Rationale is most important, but rated *easy* to get when the description is good. Hardest important need: risk (will it break code elsewhere?), then completeness. Full title adds "An Exploratory Study in Industry". |
| Pascarella et al. 2018, CSCW | **Correct.** Published in Proc. ACM Hum.-Comput. Interact. 2(CSCW), article 135. Seven needs as listed in section 1. |
| Ram et al. 2018, ESEC/FSE | **Correct.** Full title: "What makes a code change easier to review: an empirical investigation on code change reviewability". Ram and Sawant are joint first authors. |
| Baum et al., ordering | **Found two papers.** ICSME 2017 (theory of ordering) and EMSE 2019 (experiment: order effect not shown). |
| Fregnan et al. 2022 | **Correct**, ESEC/FSE 2022. Authors: Fregnan, Braz, D'Ambros, Çalikli, Bacchelli. |
| SmartBear/Cisco | **Vendor claim, not peer reviewed.** Numbers are on SmartBear's page; the e-book with the Cisco data is gated and **not verified**. |
| Sadowski et al. 2018, ICSE-SEIP | **Correct.** |
| Google eng-practices | **Correct.** Description: what and why, plus context and shortcomings. Small CLs: ~100 lines fine, ~1,000 too big. |

---

## Sources

<a id="src-bacchelli"></a>**Bacchelli & Bird 2013.** Alberto Bacchelli, Christian Bird. "Expectations, Outcomes, and Challenges of Modern Code Review". ICSE 2013, pp. 712–721. doi:10.1109/ICSE.2013.6606617. [Microsoft Research page](https://www.microsoft.com/en-us/research/?p=164195), [PDF copy](https://web.eecs.umich.edu/~weimerw/2018-481/readings/codereview.pdf).

<a id="src-tao"></a>**Tao et al. 2012.** Yida Tao, Yingnong Dang, Tao Xie, Dongmei Zhang, Sunghun Kim. "How Do Software Engineers Understand Code Changes? An Exploratory Study in Industry". FSE 2012. [Microsoft Research page](https://www.microsoft.com/en-us/research/publication/how-do-software-engineers-understand-code-changes-an-exploratory-study-in-industry/), [PDF](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/07/howdosoftwareengineersunderstandcodechanges_fse2012.pdf).

<a id="src-pascarella"></a>**Pascarella et al. 2018.** Luca Pascarella, Davide Spadini, Fabio Palomba, Magiel Bruntink, Alberto Bacchelli. "Information Needs in Contemporary Code Review". Proc. ACM Hum.-Comput. Interact. 2(CSCW), article 135, 2018. doi:10.1145/3274404. [TU Delft repository (author version)](https://repository.tudelft.nl/record/uuid:f80c7da6-6215-4a89-b20d-d98a1a02c350).

<a id="src-ram"></a>**Ram et al. 2018.** Achyudh Ram, Anand Ashok Sawant, Marco Castelluccio, Alberto Bacchelli. "What Makes a Code Change Easier to Review: An Empirical Investigation on Code Change Reviewability". ESEC/FSE 2018, pp. 201–212. doi:10.1145/3236024.3236080. [TU Delft repository](https://repository.tudelft.nl/record/uuid:8ebc82d2-45aa-4b39-a755-c49cfa78cac3), [preprint on Zenodo](https://zenodo.org/records/1323659).

<a id="src-baum2017"></a>**Baum et al. 2017.** Tobias Baum, Kurt Schneider, Alberto Bacchelli. "On the Optimal Order of Reading Source Code Changes for Review". ICSME 2017, pp. 329–340. doi:10.1109/ICSME.2017.28. [Author PDF](https://tobiasbaum.github.io/rp/optimalordering.pdf).

<a id="src-baum2019"></a>**Baum et al. 2019.** Tobias Baum, Kurt Schneider, Alberto Bacchelli. "Associating Working Memory Capacity and Code Change Ordering with Code Review Performance". Empirical Software Engineering 24(4):1762–1798, 2019. doi:10.1007/s10664-018-9676-8. [Author PDF](https://tobiasbaum.github.io/rp/memoryCodeOrderAndReview.pdf).

<a id="src-fregnan"></a>**Fregnan et al. 2022.** Enrico Fregnan, Larissa Braz, Marco D'Ambros, Gül Çalikli, Alberto Bacchelli. "First Come First Served: The Impact of File Position on Code Review". ESEC/FSE 2022. [arXiv:2208.04259](https://arxiv.org/abs/2208.04259), [conference page](https://2022.esec-fse.org/details/fse-2022-research-papers/99/First-Come-First-Served-The-Impact-of-File-Position-on-Code-Review).

<a id="src-bagirov"></a>**Bagirov et al. 2023.** Farid Bagirov, Pouria Derakhshanfar, Alexey Kalina, Elena Kartysheva, Vladimir Kovalenko. "Assessing the Impact of File Ordering Strategies on Code Review Process". Preprint, 2023. [arXiv:2306.06956](https://arxiv.org/abs/2306.06956).

<a id="src-bouraffa"></a>**Bouraffa et al. 2025.** Abir Bouraffa, Carolin Brandt, Andy Zaidman, Walid Maalej. "Not One to Rule Them All: Mining Meaningful Code Review Orders From GitHub". Preprint, 2025. [arXiv:2506.10654](https://arxiv.org/abs/2506.10654).

<a id="src-rahman"></a>**Rahman et al. 2026.** Md Shamimur Rahman, Zadia Codabux, Chanchal K. Roy. "Does Order Matter? An Empirical Investigation into the Impact of File Ordering on Code Review Effectiveness". Preprint, 2026. [arXiv:2609.22610](https://arxiv.org/abs/2609.22610).

<a id="src-sadowski"></a>**Sadowski et al. 2018.** Caitlin Sadowski, Emma Söderberg, Luke Church, Michal Sipko, Alberto Bacchelli. "Modern Code Review: A Case Study at Google". ICSE-SEIP 2018. doi:10.1145/3183519.3183525. [Google Research page](https://research.google/pubs/modern-code-review-a-case-study-at-google/), [PDF](https://storage.googleapis.com/gweb-research2023-media/pubtools/4476.pdf).

<a id="src-google-desc"></a>**Google eng-practices: CL descriptions.** [Writing good CL descriptions](https://google.github.io/eng-practices/review/developer/cl-descriptions.html).

<a id="src-google-small"></a>**Google eng-practices: small CLs.** [Small CLs](https://google.github.io/eng-practices/review/developer/small-cls.html).

<a id="src-google-nav"></a>**Google eng-practices: navigating a CL.** [Navigating a CL in review](https://google.github.io/eng-practices/review/reviewer/navigate.html).

<a id="src-smartbear"></a>**SmartBear.** "Best Practices for Code Review" (vendor web page). [smartbear.com](https://smartbear.com/learn/code-review/best-practices-for-peer-code-review/). The underlying data is in Jason Cohen's e-book "Best Kept Secrets of Peer Code Review" (SmartBear, 2006), [gated landing page](https://smartbear.com/lp/collaborator/best-kept-code-review-secrets), **not verified**.

<a id="src-smartbear-cisco"></a>**SmartBear Cisco case study.** [Cisco Systems case study page](https://smartbear.com/resources/case-studies/cisco-systems-collaborator/) (scope only: 2,500 reviews, 3.2M lines, 10 months).

<a id="src-czerwonka"></a>**Czerwonka et al. 2015.** Jacek Czerwonka, Michaela Greiler, Jack Tilford. "Code Reviews Do Not Find Bugs: How the Current Code Review Best Practice Slows Us Down". ICSE 2015 (SEIP), pp. 27–28. doi:10.1109/ICSE.2015.131. [Microsoft Research page](https://www.microsoft.com/en-us/research/?p=168182), [PDF](https://www.microsoft.com/en-us/research/wp-content/uploads/2015/05/PID3556473.pdf).

<a id="src-bosu"></a>**Bosu et al. 2015.** Amiangshu Bosu, Michaela Greiler, Christian Bird. "Characteristics of Useful Code Reviews: An Empirical Study at Microsoft". MSR 2015. doi:10.1109/MSR.2015.21. [Microsoft Research page](https://www.microsoft.com/en-us/research/?p=168510).

<a id="src-mantyla"></a>**Mäntylä & Lassenius 2009.** Mika V. Mäntylä, Casper Lassenius. "What Types of Defects Are Really Discovered in Code Reviews?". IEEE TSE 35(3):430–448, 2009. doi:10.1109/TSE.2008.71. [Author page](https://mmantyla.github.io/wiki/What+Types+of+Defects+Are+Really+Discovered+in+Code+Reviews%253F.html).

<a id="src-kemerer"></a>**Kemerer & Paulk 2009.** Chris F. Kemerer, Mark C. Paulk. "The Impact of Design and Code Reviews on Software Quality: An Empirical Study Based on PSP Data". IEEE TSE 35(4):534–550, 2009. [dblp](https://dblp.org/rec/journals/tse/KemererP09), [PDF via CORE](https://core.ac.uk/download/12208126.pdf).

<a id="src-mcintosh"></a>**McIntosh et al. 2014.** Shane McIntosh, Yasutaka Kamei, Bram Adams, Ahmed E. Hassan. "The Impact of Code Review Coverage and Code Review Participation on Software Quality: A Case Study of the Qt, VTK, and ITK Projects". MSR 2014, pp. 192–201. doi:10.1145/2597073.2597076. [Author page](https://rebels.cs.uwaterloo.ca/confpaper/2014/05/30/the-impact-of-code-review-coverage-and-code-review-participation-on-software-quality.html).

<a id="src-goncalves"></a>**Gonçalves et al. 2022.** Pavlína Wurzel Gonçalves, Enrico Fregnan, Tobias Baum, Kurt Schneider, Alberto Bacchelli. "Do Explicit Review Strategies Improve Code Review Performance? Towards Understanding the Role of Cognitive Load". Empirical Software Engineering 27(4), 2022. [doi:10.1007/s10664-022-10123-8](https://doi.org/10.1007/s10664-022-10123-8).

<a id="src-spadini"></a>**Spadini et al. 2019.** Davide Spadini, Fabio Palomba, Tobias Baum, Stefan Hanenberg, Magiel Bruntink, Alberto Bacchelli. "Test-Driven Code Review: An Empirical Study". ICSE 2019, pp. 1061–1072. doi:10.1109/ICSE.2019.00110. [TU Delft repository](https://repository.tudelft.nl/record/uuid:b275d9ed-47b7-432a-8d22-4e1456a9ff7c).

<a id="src-watanabe"></a>**Watanabe et al. 2025.** Miku Watanabe, Hao Li, Yutaro Kashiwa, Brittany Reid, Hajimu Iida, Ahmed E. Hassan. "On the Use of Agentic Coding: An Empirical Study of Pull Requests on GitHub". Preprint, 2025. [arXiv:2509.14745](https://arxiv.org/abs/2509.14745).

<a id="src-li"></a>**Li et al. 2025.** Hao Li, Haoxiang Zhang, Ahmed E. Hassan. "The Rise of AI Teammates in Software Engineering (SE) 3.0: How Autonomous Coding Agents Are Reshaping Software Engineering". Preprint, 2025. [arXiv:2507.15003](https://arxiv.org/abs/2507.15003).

<a id="src-li2026"></a>**Li et al. 2026.** Hao Li, Haoxiang Zhang, Ahmed E. Hassan. "AIDev: Studying AI Coding Agents on GitHub". Preprint, 2026. [arXiv:2602.09185](https://arxiv.org/abs/2602.09185). **Not verified** beyond the listing.

<a id="src-farrag"></a>**Farrag 2026.** Sabry E. Farrag. "Reviewing Beyond the Change: Repository Size and Existing Code Across Agent and Human Pull Requests". Preprint, 2026. [arXiv:2610.15567](https://arxiv.org/abs/2610.15567).

<a id="src-tang"></a>**Tang et al. 2024.** Ningzhi Tang, Meng Chen, Zheng Ning, Aakash Bansal, Yu Huang, Collin McMillan, Toby Jia-Jun Li. "A Study on Developer Behaviors for Validating and Repairing LLM-Generated Code Using Eye Tracking and IDE Actions". Preprint, 2024. [arXiv:2405.16081](https://arxiv.org/abs/2405.16081).

<a id="src-perry"></a>**Perry et al. 2023.** Neil Perry, Megha Srivastava, Deepak Kumar, Dan Boneh. "Do Users Write More Insecure Code with AI Assistants?". ACM CCS 2023, pp. 2785–2799. [arXiv:2211.03622](https://arxiv.org/abs/2211.03622).

<a id="src-kabir"></a>**Kabir et al. 2024.** Samia Kabir, David N. Udo-Imeh, Bonan Kou, Tianyi Zhang. "Is Stack Overflow Obsolete? An Empirical Study of the Characteristics of ChatGPT Answers to Stack Overflow Questions". CHI 2024. doi:10.1145/3613904.3642596. [arXiv:2308.02312](https://arxiv.org/abs/2308.02312).

<a id="src-tufano"></a>**Tufano et al. 2025.** Rosalia Tufano, Alberto Martin-Lopez, Ahmad Tayeb, Ozren Dabić, Sonia Haiduc, Gabriele Bavota. "Deep Learning-based Code Reviews: A Paradigm Shift or a Double-Edged Sword?". ICSE 2025. [arXiv:2411.11401](https://arxiv.org/abs/2411.11401), [conference page](https://conf.researchr.org/details/icse-2025/icse-2025-research-track/72/Deep-Learning-based-Code-Reviews-A-Paradigm-Shift-or-a-Double-Edged-Sword-).

<a id="src-cihan"></a>**Cihan et al. 2025.** Umut Cihan, Vahid Haratian, Arda İçöz, Mert Kaan Gül, Ömercan Devran, Emircan Furkan Bayendur, Baykal Mehmet Uçar, Eray Tüzün. "Automated Code Review In Practice". ICSE-SEIP 2025. [arXiv:2412.18531](https://arxiv.org/abs/2412.18531).

<a id="src-rovodev"></a>**Tantithamthavorn et al. 2026.** Kla Tantithamthavorn et al. "RovoDev Code Reviewer: A Large-Scale Online Evaluation of LLM-based Code Review Automation at Atlassian". ICSE-SEIP 2026. [arXiv:2601.01129](https://arxiv.org/abs/2601.01129).

<a id="src-frommgen"></a>**Frömmgen et al. 2024.** Alexander Frömmgen et al. "Resolving Code Review Comments with Machine Learning". ICSE-SEIP 2024, pp. 204–215. doi:10.1145/3639477.3639746. [Google Research page](https://research.google/pubs/resolving-code-review-comments-with-machine-learning/). Checked only via search summary.

---

## Implications for storybook

| Finding | Design consequence | Storybook feature |
|---|---|---|
| Understanding is the main challenge; tools don't help ([Bacchelli & Bird](#src-bacchelli)) | Optimise for "can the reviewer explain the change", not for listing diffs. | Whole book; end with "explain it back" check |
| Rationale is most important, and easy only if the description is good ([Tao](#src-tao)) | Every non-obvious choice gets its "why" written down by the author/agent. | "Why like this?" folds |
| Alternatives are the most frequent need ([Pascarella](#src-pascarella)) | Show rejected alternatives, so the reviewer doesn't have to ask. | "Why like this?" folds (rejected alternatives) |
| "Correct understanding" is the second most frequent need ([Pascarella](#src-pascarella)) | Let the reviewer confirm their reading against a plain statement of behaviour. | Given/When/Then journey; before/after pictures |
| Necessity is a need ([Pascarella](#src-pascarella)) | Say for each change part why it is needed for this journey; flag parts not on the journey. | Journey pages; an "off-journey changes" page |
| Risk (will it break code elsewhere?) is the hardest important need ([Tao](#src-tao)) | Show callers and other users of changed code, not only the changed lines. | "Stop and check" points on shared code; "who else calls this" panel |
| Completeness and consistency are hard to judge ([Tao](#src-tao)) | Show all similar places side by side so missed spots stand out. | Before/after side by side; grouped look-alike changes |
| Composite changes are hard ([Tao](#src-tao), [Ram](#src-ram)) | One journey per book; separate refactoring from behaviour change. | One-journey rule; separate "refactoring" chapter or book |
| Size, description, commit history drive reviewability ([Ram](#src-ram)) | Warn when a book gets too big; the book is the description. | Size warning; the cover page as description |
| Small changes reviewed more effectively ([Baum 2019](#src-baum2019), [Google](#src-google-small)) | Encourage splitting into several small books. | Book size limit / "split me" hint |
| Delocalized bugs tax working memory ([Baum 2019](#src-baum2019)) | Put code from different files that must agree on the same page. | Cross-file pages following the flow |
| Grouping related parts beats other orderings ([Baum 2017](#src-baum2017)) | Order by the journey (relatedness), never alphabetically. | Journey order, top to bottom and back |
| Give information before it is needed; 85% prefer bottom-up ([Baum 2017](#src-baum2017)) | Top-down journeys must introduce new types/contracts before they are used. | A "new things in this book" page up front |
| Related parts visible at the same time is best ([Baum 2017](#src-baum2017)) | Show linked code together on one screen. | Side-by-side panels; before/after |
| Make the grouping explicit ([Baum 2017](#src-baum2017)) | Tell the reviewer where they are in the journey. | Page headers with journey step; map of the flow |
| End with an overview, e.g. a test ([Baum 2017](#src-baum2017)) | Close with the scenario as a test. | Given/When/Then shown again at the end |
| Later files get less attention ([Fregnan](#src-fregnan), [Rahman](#src-rahman)) | Put the riskiest parts early, not at the end. | Risky "stop and check" points early in the book |
| Reviewers often go to the most important part first ([Google nav](#src-google-nav), [Bouraffa](#src-bouraffa)) | Mark the core of the change and let the reviewer jump to it. | "Heart of the change" page near the start |
| Review finds few defects, many maintainability issues ([Czerwonka](#src-czerwonka), [Mäntylä](#src-mantyla)) | If you want bugs found, ask for them explicitly at the right place. | "Stop and check" points asking specific correctness questions |
| Slow review finds more ([Kemerer & Paulk](#src-kemerer), [SmartBear](#src-smartbear)) | Pace the reader; one idea per page; no wall of diff. | Few lines per page; pictures over text |
| Checklists help only sometimes ([Gonçalves](#src-goncalves)) | Don't use a generic checklist; ask questions tied to this code. | Review points placed where they arise, not a list at the end |
| AI review makes reviewers focus only on flagged spots ([Tufano](#src-tufano)) | Pre-placed review points can blind the reviewer to the rest. Ask them to look at unflagged parts too. | "Stop and check" plus a "what did we not flag?" prompt |
| AI-written code feels more correct than it is ([Perry](#src-perry), [Kabir](#src-kabir)) | Fluent text and neat pictures can increase false trust. Show evidence (tests, real behaviour), not only explanation. | "Why like this?" folds link to tests or proof |
| Knowing code is AI-made makes people check more ([Tang](#src-tang)) | Say clearly which parts the agent wrote. | Cover page: author is the agent |
| Agent PRs often need follow-up for project standards ([Watanabe](#src-watanabe)) | Show where the change follows or breaks local conventions. | "Stop and check" on convention deviations |
| Reviewers refer to code outside the diff ([Farrag](#src-farrag)) | Show the existing code the change relies on, not only the diff. | Context panels on journey pages |
| Every open question costs hours of waiting ([Pascarella](#src-pascarella)) | Answer the predictable questions inside the book. | Folds; review points with the answer one click away |
