# How to grow as an engineer when you no longer write code

**Author:** Cindy Sridharan\
**Article:** [How to grow as an engineer when you no longer write
code](https://copyconstruct.medium.com/how-to-grow-as-an-engineer-when-you-no-longer-write-code-aa3cfb5c1d11)

## 1. The core message in one sentence

**When AI makes writing code cheap, an engineer's value shifts from
producing code to exercising sound engineering judgement about what to
build, how to build it, and whether the result is actually correct.**

This is the central argument of the article.

The author is not arguing that software engineering is dead. She is
arguing that we need to redefine what makes someone a good software
engineer.

Historically, we developed engineering expertise by writing code,
debugging it, building systems, and learning from failures.

AI breaks the relationship between writing more code and becoming a
better engineer.

You can now: - Generate 10,000 lines of code without understanding the
architecture. - Build an application without understanding its runtime
behaviour. - Merge pull requests without recognizing poor design
decisions. - Deliver more features without creating more customer value.

The critical distinction is:

> **Old engineering model**
>
> Code\
> Write → Debug → Build → Learn
>
> **Emerging engineering model**
>
> Judgement\
> Decide → Experiment → Verify → Learn
>
> **The important shift:** Software production and engineering expertise
> are no longer automatically correlated.

This is probably the most important insight in the entire article.

## 2. The five major ideas you should take away

### 1. Technical judgement, or "taste", becomes your competitive advantage

The author defines taste as technical judgement.

It means being able to answer two fundamental questions:

-   What should we build?
-   How should we build it?

Consider an example.

You ask an AI agent to build an order-processing service.

It produces a working implementation with: - REST APIs - Database
integration - Redis caching - Message queues - Retry mechanisms -
Logging

A mediocre engineer evaluates whether the code works.

A strong engineer asks:

-   Do we actually need a message queue?
-   What happens if the payment succeeds but the order database
    transaction fails?
-   Are retries idempotent?
-   Can duplicate events create duplicate orders?
-   What happens when Redis becomes unavailable?
-   Is eventual consistency acceptable here?
-   What is the operational cost of this architecture?

**The distinction is that the first engineer evaluates implementation,
while the second evaluates the engineering decisions behind it.**

AI can generate the implementation. You need to develop the judgement to
recognize whether its decisions make sense.

### 2. Maximize goodput, not throughput

This is another important concept from the article.

  Concept      Meaning
  ------------ ---------------------------------------
  Throughput   Amount of software produced
  Goodput      Amount of valuable software delivered

Imagine an engineer using AI to deliver 20 features in a week.

Another engineer delivers two features that eliminate major customer
pain points and improve system reliability.

The second engineer might create considerably more value.

The author argues that engineers must develop the ability to identify
what is worth building and, equally importantly, what should not be
built.

**Your takeaway:** Stop measuring your engineering growth by how much
code you produce. Measure it by the problems you can independently
identify and solve.

### 3. Learn to tame complexity

AI makes it incredibly easy to introduce complexity.

It can generate: - Unnecessary abstractions. - Excessive design
patterns. - Over-engineered architectures. - Unnecessary
microservices. - Complicated dependency chains. - Multiple layers of
indirection.

The author emphasizes that humans must actively simplify AI-generated
solutions.

For example:

An AI agent proposes five microservices for a relatively simple business
requirement.

A strong engineer questions whether a modular monolith would be
sufficient.

The ability to recognize unnecessary complexity is an important
engineering skill.

**Your takeaway:** Learn to simplify systems, not just build them.

### 4. Become a generalist with deep expertise in selected areas

The author introduces an interesting concept: *Jack of all trades,
master of some.*

AI can help you work in unfamiliar languages, frameworks, and technical
domains.

You don't necessarily need to become an expert in every technology.

However, you need: - Broad familiarity with the technology landscape. -
Deep conceptual knowledge in a few foundational areas. - Enough
technical understanding to guide AI toward good solutions. - The ability
to evaluate whether its output follows industry practices.

For example, you might not be a Rust expert, but you should understand
enough about memory management, concurrency, and performance to evaluate
an AI-generated Rust implementation.

### 5. Experimentation is how engineers continue learning

This is arguably the most actionable part of the article.

The author argues that engineers traditionally learned through coding
and debugging.

If AI removes much of that manual work, we need another deliberate
learning mechanism.

Her answer is experimentation.

She proposes four stages:

1.  **Build multiple prototypes**

    Ask AI to implement different approaches to the same problem.

2.  **Verify and compare**

    Benchmark, test, inspect and compare the implementations.

3.  **Interpret the results**

    Understand why one implementation performed better than another.

4.  **Iterate**

    Refine your assumptions, explore alternatives and repeat.

An important detail: Don't ask AI to do all the thinking and
verification for you.

If you already know exactly what success looks like, much of the work
can be automated.

But if you want to grow, deliberately take on problems where you don't
know the answer upfront.

That uncertainty is where learning happens.

------------------------------------------------------------------------

## 3. What this means for a human coder

There is an important nuance here.

**You should not abandon coding. You should stop treating coding as the
primary measure of your engineering competence.**

I would divide engineering capability into three layers:

> **Layer 1: Implementation**\
> *Increasingly automated*
>
> Writing syntax, boilerplate, CRUD APIs, routine refactoring, basic
> test generation and debugging.
>
> ------------------------------------------------------------------------
>
> **Layer 2: Engineering fundamentals**\
> *Must retain depth*
>
> Data structures, algorithms, databases, networking, concurrency,
> distributed systems, operating systems, security and software
> architecture.
>
> ------------------------------------------------------------------------
>
> **Layer 3: Engineering judgement**\
> *Develop deliberately*
>
> Problem discovery, architecture decisions, trade-off analysis,
> experimentation, validation, risk assessment and understanding
> business impact.

The mistake would be to focus entirely on Layer 1 because it is
familiar, or entirely on Layer 3 without developing the technical
fundamentals needed to make sound decisions.

You need both Layers 2 and 3.

## 4. My interpretation: What should a human engineer become?

I would describe the future-oriented engineer as someone who can perform
five jobs.

  -----------------------------------------------------------------------
  Capability                          What it means in practice
  ----------------------------------- -----------------------------------
  Problem solver                      Identifies the actual problem
                                      rather than blindly implementing
                                      requirements.

  System thinker                      Understands how components interact
                                      and how failures propagate.

  Technical decision-maker            Evaluates competing designs and
                                      their trade-offs.

  Verification engineer               Establishes independent evidence
                                      that a solution works.

  AI orchestrator                     Directs agents, supplies context,
                                      establishes constraints and
                                      evaluates their outputs.
  -----------------------------------------------------------------------

Notice something important: verification is not simply running tests.

It involves establishing whether the test itself is trustworthy, whether
the test environment represents production, whether the metrics are
meaningful, and whether the evidence supports the conclusion.

The author's RPC example demonstrates this particularly well.

She wanted to compare a new HTTP/2 implementation against an existing
RPC framework. AI generated prototypes and helped investigate
performance.

However, the benchmarking infrastructure itself contained bugs.
Initially, the observed performance differences were misleading.

Even when the AI helped investigate, human engineering judgement was
necessary to question the measurements, examine assumptions and
establish what was actually happening.

This is a much deeper engineering activity than simply reviewing
generated code.

------------------------------------------------------------------------

## 5. Practical takeaways for your engineering career

Now let's translate the article into actions.

I would prioritize six capabilities.

### A. Develop first-principles understanding

Don't just learn how to use technologies. Understand the underlying
mechanisms.

For example:

  -----------------------------------------------------------------------
  Instead of learning only...         Understand...
  ----------------------------------- -----------------------------------
  Spring Boot                         HTTP request lifecycle, dependency
                                      injection, threading, JVM

  PostgreSQL                          Indexes, query planning,
                                      transactions, isolation levels

  Redis                               Caching strategies, eviction,
                                      consistency, invalidation

  Kafka                               Distributed logs, partitions,
                                      ordering, delivery semantics

  Kubernetes                          Containers, networking, scheduling,
                                      resource limits

  Microservices                       Distributed transactions, failure
                                      isolation, consistency
  -----------------------------------------------------------------------

The distinction matters because frameworks change. Underlying principles
transfer.

### B. Become exceptional at debugging

AI can suggest fixes. Your job is to understand the failure.

Develop the ability to investigate: - Unexpected application
behaviour. - Memory leaks. - Race conditions. - Deadlocks. - Network
failures. - Database bottlenecks. - Performance degradation. -
Production incidents.

Learn to construct a hypothesis, collect evidence, isolate variables and
establish root cause.

This is one of the best ways to develop engineering intuition.

### C. Become excellent at evaluating alternatives

For every meaningful engineering problem, consider multiple solutions.

Example: Your application needs to process 100,000 events.

Ask AI to build three alternatives:

1.  Synchronous REST processing.
2.  Asynchronous Kafka-based processing.
3.  Batch processing.

Then compare:

-   Throughput.
-   P95/P99 latency.
-   Resource consumption.
-   Failure recovery.
-   Operational complexity.
-   Data consistency.
-   Cost.

Don't accept AI's recommendation without examining the evidence.

### D. Learn to design verification systems

This is particularly important.

A test suite that passes does not automatically prove that a system is
correct.

Learn: - Property-based testing. - Mutation testing. - Fuzz testing. -
Contract testing. - Integration testing. - Load and stress testing. -
Chaos engineering. - Security testing. - Observability and production
monitoring.

Your goal should be to establish confidence in software, not merely
produce green test reports.

### E. Develop product and business understanding

Engineering decisions should connect to business outcomes.

For example:

A team wants to reduce API response time from 200 ms to 100 ms.

A technically enthusiastic engineer might immediately introduce caching.

A more mature engineer asks: - Does the latency actually affect customer
experience? - Which endpoints are responsible? - What is the cost of
optimization? - Will caching introduce stale data? - Is the improvement
worth the additional operational complexity?

This is engineering judgement.

### F. Continue writing code, but change why you write it

Write code to understand unfamiliar concepts, validate hypotheses and
explore alternative implementations.

Don't write code just to prove that you can write code.

Use AI as an accelerator, but make sure you can explain the
implementation, its assumptions, its limitations and its failure modes.

------------------------------------------------------------------------

# 6. Applying this to your situation: SDET moving towards AI engineering

There is an interesting opportunity here.

You have 10 years of SDET experience, Java background, and exposure to
testing in-house AI agents using a DeepEval-based framework. You also
want to develop the skills required to eventually build AI agents rather
than remain limited to testing them.

I think the article has a particularly relevant message for this
transition.

**Don't become someone who merely knows how to test AI-generated
software. Become someone who understands how to design, build, evaluate
and operate AI-powered systems.**

Here is how I would translate the article into your learning priorities.

## Your five technical development areas

### 1. System design and architecture

Learn how developers design real-world systems. Understand APIs,
databases, distributed systems, caching, messaging, scalability and
failure handling.

Target: Independently evaluate an architecture proposed by an AI agent.

### 2. Software development fundamentals

Strengthen Java, OOP, SOLID, design patterns, concurrency, APIs,
persistence, exception handling and application structure.

Target: Understand and modify an AI-generated production-quality
application.

### 3. AI engineering

Learn LLM fundamentals, embeddings, RAG, tool calling, agent
orchestration, memory, evaluation and guardrails.

Target: Build an agent that solves a meaningful business problem.

### 4. Advanced verification engineering

Extend your existing testing experience into reliability, performance,
security, observability, AI evaluation and adversarial testing.

Target: Establish measurable confidence in complex software and AI
systems.

### 5. Engineering judgement

Practice design reviews, trade-off analysis, technical decision records,
root-cause analysis and evaluating competing implementations.

Target: Explain why a solution is appropriate, not merely why it works.

## 7. A practical weekly exercise based on the article

This is the part I would actually implement.

Instead of spending all your learning time watching courses, reserve
time for engineering experiments.

Consider this example:

**Problem: Build an AI-powered customer support agent.**

  -----------------------------------------------------------------------
  Day                     Activity                What you develop
  ----------------------- ----------------------- -----------------------
  Monday                  Define requirements and Problem-solving
                          architecture            

  Tuesday                 Ask AI to build two     Design exploration
                          different architectures 

  Wednesday               Implement and inspect   Development
                          both approaches         understanding

  Thursday                Build evaluation and    Verification
                          failure scenarios       

  Friday                  Compare results,        Engineering judgement
                          identify weaknesses and 
                          simplify                
  -----------------------------------------------------------------------

At the end of the exercise, document:

1.  What problem were you solving?
2.  What were the alternative approaches?
3.  What assumptions did you make?
4.  What did the experiments demonstrate?
5.  Why did you select the final architecture?
6.  What would you change if the system had 10 times the traffic?

That last question forces you to think beyond the implementation.

Repeat this with progressively harder problems.

## 8. One important warning: Don't become dependent on AI

There is a potential trap in the article's message.

You might interpret it as:

"I don't need to understand code anymore because AI can write it."

That is an incorrect interpretation.

Consider two engineers:

**Engineer A** - Uses AI for everything. - Accepts generated
implementations. - Asks AI to debug failures. - Accepts AI's
explanations. - Delivers features quickly.

**Engineer B** - Uses AI for implementation. - Understands the
underlying system. - Challenges architectural decisions. - Independently
validates results. - Investigates unexpected behaviour. - Can explain
technical trade-offs.

Engineer B has a much stronger foundation for long-term growth.

The distinction is not whether AI writes 100% of the code. It is whether
you retain the ability to independently reason about the system.

------------------------------------------------------------------------

# 9. My final recommendation

I would take three principles from this article and make them permanent
parts of your engineering development.

> **Principle 1: Never outsource understanding.**
>
> Let AI write the implementation. Make sure you understand the
> architecture, execution flow, assumptions and failure scenarios.
>
> ------------------------------------------------------------------------
>
> **Principle 2: Learn through experiments, not just courses.**
>
> Every major concept you learn should eventually become a working
> experiment. Compare approaches, measure results and explain what you
> discovered.
>
> ------------------------------------------------------------------------
>
> **Principle 3: Optimize for engineering judgement.**
>
> Your career progression should be measured by the complexity of
> problems you can independently reason about and solve, not the amount
> of code you can produce.

## A question worth keeping in mind

Imagine that tomorrow you join a team where:

-   AI writes every line of application code.
-   AI generates unit and integration tests.
-   AI reviews pull requests.
-   AI investigates production failures.
-   AI proposes architectural changes.

**What is the contribution that makes the team need your engineering
expertise?**

My answer would be:

Your ability to identify the right problem, understand the system,
challenge incorrect assumptions, establish trustworthy evidence, make
sound technical decisions and take responsibility for the outcome.

That is the engineer I would work towards becoming.

And one final point: don't get trapped in another endless learning
roadmap. Pick a real system, build it with AI, understand it deeply,
break it deliberately, measure it and improve it. That is how you
convert knowledge into engineering judgement.
