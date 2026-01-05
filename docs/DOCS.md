# Documentation Index

Quick reference to all documentation files in this project.

## 📚 Main Documentation

### **[README.md](README.md)** - Complete Documentation
The main comprehensive documentation covering:
- Features and architecture
- Setup instructions
- Usage examples
- Configuration options
- Cost estimation
- Troubleshooting

**Start here** for complete understanding of the system.

---

### **[QUICK_START.md](QUICK_START.md)** - 5-Minute Setup
Get started quickly with step-by-step setup:
- Prerequisites
- Installation
- API key configuration
- First validation run
- Common issues

**Start here** if you want to run the project immediately.

---

## 🔬 Specialized Guides

### **[EXPERIMENT_GUIDE.md](EXPERIMENT_GUIDE.md)** - Judge Mode Experiments
Test different LLM judge approaches:
- 4 different judge modes explained
- Benchmark all approaches
- Cost vs. accuracy analysis
- Production recommendations

**Use this** to compare and optimize LLM judge configurations.

---

### **[CACHE_GUIDE.md](CACHE_GUIDE.md)** - Search Caching
Understand and manage the search result cache:
- How caching works
- Cache management commands
- Cost savings analysis
- Troubleshooting

**Use this** to optimize SerpAPI costs and performance.

---

## 📖 Architecture References

### **[docs/RFC-019.md](docs/RFC-019.md)** - LLM-as-a-Judge Approach
Detailed architecture of the LLM judging system:
- Single-source judge
- Multi-agent collaboration
- Meta-judge auditing
- Weak-to-strong distillation
- Heuristics and best practices

**Read this** to understand the theoretical foundation.

---

### **[docs/RFC-020.md](docs/RFC-020.md)** - Validation Pipeline
Dual-flow validation pipeline design:
- Flow A: Search-anchored validation
- Flow B: Candidate discovery & recovery
- Evidence extraction (HTML crawling)
- Multi-LLM voting
- Repair actions and persistence

**Read this** to understand the complete workflow.

---

## 🛠️ Utility Scripts

### **[setup_venv.sh](setup_venv.sh)** - Automated Setup (macOS/Linux)
Bash script that automates:
- Virtual environment creation
- Dependency installation
- .env file creation
- Installation verification

### **[activate_venv.sh](activate_venv.sh)** - Quick Activation
Quick script to activate virtual environment.

### **[cache_manager.py](cache_manager.py)** - Cache Management
CLI tool for managing search cache:
```bash
python cache_manager.py list    # List cached searches
python cache_manager.py stats   # Show statistics
python cache_manager.py clear   # Clear cache
```

### **[benchmark.py](benchmark.py)** - Mode Comparison
Compare different LLM judge modes:
```bash
python benchmark.py tests/test_cases.json
```

---

## 📊 Quick Reference

| Need | Document |
|------|----------|
| **Get started quickly** | [QUICK_START.md](QUICK_START.md) |
| **Complete reference** | [README.md](README.md) |
| **Test judge modes** | [EXPERIMENT_GUIDE.md](EXPERIMENT_GUIDE.md) |
| **Manage cache** | [CACHE_GUIDE.md](CACHE_GUIDE.md) |
| **Understand architecture** | [RFC-019.md](docs/RFC-019.md), [RFC-020.md](docs/RFC-020.md) |

---

## 🎯 Recommended Reading Order

### For First-Time Users:
1. **[QUICK_START.md](QUICK_START.md)** - Get it running
2. **[README.md](README.md)** - Understand features
3. **[EXPERIMENT_GUIDE.md](EXPERIMENT_GUIDE.md)** - Optimize configuration

### For In-Depth Understanding:
1. **[README.md](README.md)** - System overview
2. **[RFC-019.md](docs/RFC-019.md)** - Judge architecture
3. **[RFC-020.md](docs/RFC-020.md)** - Pipeline design
4. **[EXPERIMENT_GUIDE.md](EXPERIMENT_GUIDE.md)** - Practical testing

### For Production Deployment:
1. **[EXPERIMENT_GUIDE.md](EXPERIMENT_GUIDE.md)** - Choose best mode
2. **[CACHE_GUIDE.md](CACHE_GUIDE.md)** - Optimize costs
3. **[README.md](README.md)** - Configuration reference

---

**All documentation maintained in project root for easy access.**

