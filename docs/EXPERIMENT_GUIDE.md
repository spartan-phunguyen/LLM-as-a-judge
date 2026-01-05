# LLM Judge Experimentation Guide

Complete guide to testing different LLM judge approaches: single judge, parallel same role, parallel different roles, and with meta-judge.

## 🧪 Available Judge Modes

### 1. Single Judge (Benchmark)
**Mode**: `single`

Uses only ONE LLM to make judgments. Fastest and cheapest, good for baseline comparison.

```env
JUDGE_MODE=single
PRIMARY_JUDGE=openai  # or claude, or gemini
```

**Use Case**: Baseline benchmark, cost-sensitive scenarios, quick testing

### 2. Parallel LLMs - Same Role
**Mode**: `parallel_same`

Uses ALL 3 LLMs with the SAME generic prompt (no role specialization).

```env
JUDGE_MODE=parallel_same
```

**Use Case**: Test if multiple perspectives help without specialization

### 3. Parallel LLMs - Different Roles (Default)
**Mode**: `parallel_different`

Uses ALL 3 LLMs with SPECIALIZED roles:
- **OpenAI**: Entity matching & collision detection
- **Claude**: Content depth & industry analysis
- **Gemini**: Web realism & redirect handling

```env
JUDGE_MODE=parallel_different
```

**Use Case**: Production use, maximum accuracy, leveraging model strengths

### 4. With Meta-Judge
**Mode**: `with_meta`

Uses parallel different roles + adds a META-JUDGE that audits the results.

```env
JUDGE_MODE=with_meta
```

**Use Case**: Critical validations, quality assurance, reducing false positives

## 🚀 Quick Start

### Run Specific Mode

```bash
# Edit .env
nano .env

# Set mode:
JUDGE_MODE=single              # or parallel_same, parallel_different, with_meta
PRIMARY_JUDGE=openai           # only for single mode

# Run
python main.py tests/test_cases.json
```

### Benchmark All Modes (Recommended)

```bash
# Compare all approaches
python benchmark.py tests/test_cases.json

# Quick test (5 cases)
python benchmark.py tests/test_cases.json --limit 5

# Save results
python benchmark.py tests/test_cases.json -o results/benchmark.json

# Test specific modes
python benchmark.py tests/test_cases.json --modes single parallel_different
```

### Expected Output

```
================================================================================
BENCHMARK RESULTS COMPARISON
================================================================================
Mode                     Time(s)  Avg/Lead  Valid  Recovered  Confidence  Success%
----------------------------------------------------------------------------------
single_openai           120.5    6.7       10     3          0.78        72.2%
single_claude           135.2    7.5       9      4          0.76        72.2%
single_gemini           110.8    6.2       11     2          0.80        72.2%
parallel_same           45.3     2.5       10     4          0.79        77.8%
parallel_different      43.7     2.4       11     5          0.82        88.9%
with_meta               52.1     2.9       11     5          0.85        88.9%

📊 KEY INSIGHTS:
⚡ Fastest: single_gemini (6.2s per lead)
🎯 Highest Confidence: with_meta (0.85)
✅ Best Success Rate: parallel_different (88.9%)
```

## 📊 Understanding Results

### Benchmark Output

```
BENCHMARK RESULTS COMPARISON
================================================================================
Mode                           Time(s)    Avg/Lead   Valid    Recovered  Review    Confidence   Success%  
--------------------------------------------------------------------------------
single_openai                  120.5      6.7        10       3          5         0.78         72.2      
single_claude                  135.2      7.5        9        4          5         0.76         72.2      
single_gemini                  110.8      6.2        11       2          5         0.80         72.2      
parallel_same                  45.3       2.5        10       4          4         0.79         77.8      
parallel_different             43.7       2.4        11       5          2         0.82         88.9      
with_meta                      52.1       2.9        11       5          2         0.85         88.9      
```

### Key Metrics

| Metric | Description | Higher is Better |
|--------|-------------|------------------|
| **Time(s)** | Total execution time | ❌ No (faster is better) |
| **Avg/Lead** | Average seconds per lead | ❌ No (faster is better) |
| **Valid** | Number of valid leads found | ✅ Yes |
| **Recovered** | URLs corrected via Flow B | ✅ Yes |
| **Review** | Cases needing human review | ❌ No (fewer is better) |
| **Confidence** | Average confidence score | ✅ Yes |
| **Success%** | (Valid + Recovered) / Total | ✅ Yes |

## 🔬 Experiment Scenarios

### Experiment 1: Which Single Judge is Best?

**Goal**: Find the best individual LLM

```bash
python benchmark.py tests/test_cases.json --modes single
```

**Expected Findings**:
- OpenAI: Best for brand name matching
- Claude: Best for content understanding
- Gemini: Best for web technical signals

### Experiment 2: Does Role Specialization Help?

**Goal**: Compare same vs. different roles

```bash
python benchmark.py tests/test_cases.json --modes parallel_same parallel_different
```

**Expected Findings**:
- Different roles should have higher confidence
- Better at catching edge cases
- Slightly slower due to role-specific prompts

### Experiment 3: Is Meta-Judge Worth It?

**Goal**: Measure meta-judge value

```bash
python benchmark.py tests/test_cases.json --modes parallel_different with_meta
```

**Expected Findings**:
- Meta-judge adds ~20% more time
- Reduces false positives
- Better confidence calibration

### Experiment 4: Cost vs. Accuracy Trade-off

**Goal**: Find optimal cost/accuracy balance

```bash
python benchmark.py tests/test_cases.json --modes all
```

**Compare**:
- Single judge: Lowest cost, baseline accuracy
- Parallel different: Best accuracy, 3x cost
- With meta: Highest quality, 4x cost

## 📈 Real-World Examples

### Example 1: Budget-Conscious

**Scenario**: 10,000 leads/month, limited budget

**Recommendation**: `single` mode with OpenAI
```env
JUDGE_MODE=single
PRIMARY_JUDGE=openai
```

**Trade-offs**:
- ✅ Cheapest (~$60/month)
- ✅ Fastest
- ❌ Lower confidence
- ❌ May miss edge cases

### Example 2: Production Quality

**Scenario**: Enterprise validation, quality is critical

**Recommendation**: `parallel_different` mode
```env
JUDGE_MODE=parallel_different
```

**Trade-offs**:
- ✅ High accuracy
- ✅ Catches most edge cases
- ✅ Good confidence scores
- ❌ 3x cost (~$180/month for 10k leads)

### Example 3: Mission Critical

**Scenario**: Financial/legal compliance, zero tolerance for errors

**Recommendation**: `with_meta` mode
```env
JUDGE_MODE=with_meta
```

**Trade-offs**:
- ✅ Highest quality
- ✅ Meta-auditing catches issues
- ✅ Best confidence calibration
- ❌ Highest cost (~$240/month for 10k leads)
- ❌ Slowest

## 🔍 Detailed Mode Comparison

### Single Judge

```python
# What happens:
1. Load evidence
2. Call ONE LLM (OpenAI/Claude/Gemini)
3. Return verdict directly

# Output:
🤖 Using single judge: OPENAI
  OpenAI: YES (confidence: 0.92)
📊 Result: VALID (confidence: 0.92)
```

**Pros**: Fast, cheap, simple
**Cons**: Single point of failure, potential bias

### Parallel Same Role

```python
# What happens:
1. Load evidence
2. Call ALL 3 LLMs with SAME prompt (in parallel)
3. Aggregate votes with weights

# Output:
🤖 Consulting LLM judges in parallel (same role)...
  Gemini: YES (confidence: 0.90)
  Claude: YES (confidence: 0.91)
  OpenAI: YES (confidence: 0.92)
📊 Result: VALID (confidence: 0.91)
```

**Pros**: Multiple perspectives, no specialization needed
**Cons**: May not leverage model strengths

### Parallel Different Roles

```python
# What happens:
1. Load evidence
2. Call ALL 3 LLMs with SPECIALIZED prompts (in parallel)
3. Aggregate votes with role-aware weights

# Output:
🤖 Consulting LLM judges in parallel (specialized roles)...
  OpenAI: YES (confidence: 0.95)  # Entity focus
  Claude: YES (confidence: 0.92)   # Content focus
  Gemini: YES (confidence: 0.88)   # Web focus
📊 Result: VALID (confidence: 0.93)
```

**Pros**: Leverages strengths, better accuracy
**Cons**: More complex, requires role tuning

### With Meta-Judge

```python
# What happens:
1. Load evidence
2. Call ALL 3 LLMs with specialized prompts (in parallel)
3. Aggregate votes
4. Meta-judge AUDITS the aggregated result
5. May adjust confidence or escalate to human review

# Output:
🤖 Consulting LLM judges in parallel (specialized roles)...
  OpenAI: YES (confidence: 0.95)
  Claude: YES (confidence: 0.92)
  Gemini: YES (confidence: 0.88)
🔍 Applying meta-judge audit...
  Meta-judge: APPROVE
  Meta insights: Evidence well-used, Reasoning consistent
📊 Result: VALID (confidence: 0.93)
```

**Pros**: Quality assurance, catches errors, best confidence
**Cons**: Slowest, most expensive

## 💰 Cost Analysis

### Per Lead Cost (estimated)

| Mode | LLM Calls | Cost/Lead | Time/Lead |
|------|-----------|-----------|-----------|
| Single | 1 | $0.002 | 6-8s |
| Parallel Same | 3 | $0.006 | 3-4s |
| Parallel Different | 3 | $0.006 | 3-4s |
| With Meta | 4 | $0.008 | 4-5s |

### For 10,000 Leads/Month

| Mode | Monthly Cost | Monthly Time | Accuracy (est.) |
|------|--------------|--------------|-----------------|
| Single | $20 | 19 hours | 75% |
| Parallel Same | $60 | 9 hours | 82% |
| Parallel Different | $60 | 9 hours | 88% |
| With Meta | $80 | 12 hours | 92% |

## 🎯 Recommendations by Use Case

### Research & Development
**Mode**: All modes (benchmark)
**Why**: Need to understand trade-offs

### MVP / Prototype
**Mode**: `single` with OpenAI
**Why**: Fast iteration, low cost

### Production (Standard)
**Mode**: `parallel_different`
**Why**: Best accuracy/cost balance

### Production (High Stakes)
**Mode**: `with_meta`
**Why**: Maximum quality, worth the cost

### Cost-Optimized Production
**Mode**: `single` with caching
**Why**: Acceptable accuracy, minimal cost

## 🔧 Advanced Configuration

### Custom Weights

```env
# Give more weight to Claude
OPENAI_WEIGHT=0.3
CLAUDE_WEIGHT=0.5
GEMINI_WEIGHT=0.2
```

### Hybrid Approach

```python
# Use different modes for different flows
# Flow A: Single judge (fast)
# Flow B: Parallel different (thorough)

# Edit src/flows/flow_a.py and flow_b.py to override mode
```

### A/B Testing

```bash
# Run same cases with different modes
python benchmark.py tests/batch1.json --modes single > results_single.txt
python benchmark.py tests/batch1.json --modes parallel_different > results_parallel.txt

# Compare manually or with diff tool
```

## 📝 Best Practices

1. **Start Simple**: Begin with `single` mode to establish baseline
2. **Measure First**: Use benchmark script before committing to a mode
3. **Consider Cache**: All modes benefit equally from search caching
4. **Test on Subset**: Use `--limit` for quick experiments
5. **Document Findings**: Keep notes on which mode works best for your data
6. **Monitor Costs**: Track API usage per mode
7. **Iterate**: Adjust weights and thresholds based on results

## 🐛 Troubleshooting

### Meta-Judge Fails
- Falls back to parallel different mode automatically
- Check OpenAI API key and quota

### Inconsistent Results
- Try multiple runs (LLMs have some randomness)
- Check if test cases are deterministic
- Review cache (may need to clear)

### One Judge Always Fails
- Check that specific API key
- Review rate limits
- May need to exclude that judge

## 📚 Related Documentation

- [README.md](README.md) - Main documentation
- [RFC-019.md](docs/RFC-019.md) - LLM-as-a-Judge architecture
- [RFC-020.md](docs/RFC-020.md) - Validation pipeline

## 🎓 Learning Path

1. **Week 1**: Run benchmark on small dataset (5-10 cases)
2. **Week 2**: Analyze results, pick best mode for your data
3. **Week 3**: Run full validation with chosen mode
4. **Week 4**: Fine-tune weights and thresholds
5. **Ongoing**: Monitor and adjust based on production feedback

Happy experimenting! 🚀

