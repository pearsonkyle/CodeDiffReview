# CGC Bundle Quick Reference

> Historical design/planning snapshot. Its versions, inventories, proposed commands, and completion claims are not the current runtime contract. Use the [current documentation](https://codegraphcontext.github.io/), [CLI reference](https://codegraphcontext.github.io/reference/cli/), and [bundle guide](https://codegraphcontext.github.io/guides/bundles/) for supported behavior.

## 🚀 Quick Start

```bash
# Load a pre-indexed bundle
cdr load numpy.cgc

# Export your project
cdr export my-project.cgc --repo /path/to/project

# Import a bundle
cdr bundle import bundle.cgc --clear
```

## 📦 Bundle Commands

### Export
```bash
# Export specific repository
cdr bundle export OUTPUT.cgc --repo /path/to/repo

# Export all indexed repositories
cdr bundle export all-repos.cgc

# Export without statistics (faster)
cdr bundle export quick.cgc --repo /path/to/repo --no-stats

# Shortcut
cdr export OUTPUT.cgc --repo /path/to/repo
```

### Import
```bash
# Import bundle (add to existing graph)
cdr bundle import BUNDLE.cgc

# Import and clear existing data
cdr bundle import BUNDLE.cgc --clear
```

### Load
```bash
# Load bundle (convenience command)
cdr load BUNDLE.cgc

# Load and clear existing data
cdr load BUNDLE.cgc --clear

# Future: Download from registry
cdr load numpy  # Will download numpy.cgc
```

## 🌐 Download Pre-indexed Bundles

```bash
# From GitHub Releases
wget https://github.com/CodeGraphContext/CodeGraphContext/releases/latest/download/numpy-1.26.4.cgc

# Load it
cdr load numpy-1.26.4.cgc

# Start using
cdr find name linalg
```

## 🛠️ Create Your Own Bundle

### Method 1: From Existing Index
```bash
# Index your project
cdr index /path/to/project

# Export to bundle
cdr export my-project.cgc --repo /path/to/project
```

### Method 2: Using Helper Script
```bash
# Clone, index, and export in one go
./scripts/create-bundle.sh owner/repo [output-name]

# Example
./scripts/create-bundle.sh numpy/numpy
```

### Method 3: Manual Process
```bash
# Clone repository
git clone https://github.com/owner/repo
cd repo

# Index it
cdr index .

# Get version info
COMMIT=$(git rev-parse --short HEAD)
TAG=$(git describe --tags --abbrev=0 2>/dev/null || echo "main")

# Export with version
cdr export "repo-${TAG}-${COMMIT}.cgc" --repo .
```

## 📊 Inspect Bundles

```bash
# List contents
unzip -l bundle.cgc

# View metadata
unzip -p bundle.cgc metadata.json | jq

# View statistics
unzip -p bundle.cgc stats.json | jq

# Read README
unzip -p bundle.cgc README.md

# Extract bundle
unzip bundle.cgc -d extracted/
```

## 🔄 Common Workflows

### Workflow 1: Load Famous Library
```bash
# Download
wget https://github.com/.../numpy.cgc

# Load
cdr load numpy.cgc

# Query
cdr find name array
cdr analyze deps numpy.linalg
```

### Workflow 2: Share Team Project
```bash
# Developer A: Create bundle
cdr index /path/to/company-api
cdr export company-api.cgc --repo /path/to/company-api

# Share file (email, S3, GitHub, etc.)

# Developer B: Load bundle
cdr load company-api.cgc

# Start working
cdr find name authenticate
```

### Workflow 3: CI/CD Analysis
```bash
# Load pre-indexed dependencies
cdr load fastapi.cgc
cdr load sqlalchemy.cgc

# Index your code
cdr index ./my-api

# Analyze
cdr analyze deps my_api
cdr analyze complexity --threshold 10
```

### Workflow 4: Educational Exploration
```bash
# Load famous codebase
cdr load django.cgc

# Explore
cdr find name authenticate
cdr analyze callers authenticate
cdr analyze chain login authenticate --depth 10
```

## 🎯 Bundle Naming Convention

```
<repo-name>-<version>-<commit>.cgc
```

Examples:
- `numpy-1.26.4-a1b2c3d.cgc`
- `pandas-2.1.0-xyz789.cgc`
- `my-project-v1.0.0-abc123.cgc`

## 📈 Bundle Statistics

After export, check stats:
```bash
unzip -p bundle.cgc stats.json | jq
```

Output:
```json
{
  "total_nodes": 15234,
  "total_edges": 42156,
  "files": 1342,
  "nodes_by_type": {
    "Function": 8211,
    "Class": 942,
    "File": 1342,
    "Module": 156
  },
  "edges_by_type": {
    "CALLS": 25432,
    "INHERITS": 1234,
    "IMPORTS": 5678
  }
}
```

## 🔐 Security Best Practices

```bash
# Always verify bundle source
unzip -p bundle.cgc metadata.json | jq .repo

# Check commit hash matches official repo
unzip -p bundle.cgc metadata.json | jq .commit

# Use --clear cautiously (deletes existing data)
cdr load bundle.cgc --clear  # Only if you're sure!

# Keep backups before importing
cdr export backup.cgc  # Backup current state
cdr load new-bundle.cgc  # Then load new bundle
```

## 🐛 Troubleshooting

### Bundle Import Fails
```bash
# Check bundle integrity
unzip -t bundle.cgc

# Verify format version
unzip -p bundle.cgc metadata.json | jq .cgc_version

# Try with --clear flag
cdr load bundle.cgc --clear
```

### Large Bundle Performance
```bash
# For very large bundles, be patient
# Import happens in batches of 1000 nodes

# Monitor progress in logs
cdr load large-bundle.cgc 2>&1 | tee import.log
```

### Version Mismatch
```bash
# Check your CGC version
cdr --version

# Check bundle version
unzip -p bundle.cgc metadata.json | jq .cgc_version

# Update if needed
pip install --upgrade codegraphcontext
```

## 📚 Available Pre-indexed Bundles

| Repository | Description | Typical Size |
|------------|-------------|--------------|
| **numpy** | Scientific computing | ~50MB |
| **pandas** | Data analysis | ~80MB |
| **fastapi** | Web framework | ~15MB |
| **requests** | HTTP library | ~10MB |
| **flask** | Web framework | ~12MB |

Download from: [GitHub Releases](https://github.com/CodeGraphContext/CodeGraphContext/releases)

## 🔗 Related Commands

```bash
# Index management
cdr index .              # Index current directory
cdr list                 # List indexed repos
cdr delete /path/to/repo # Delete indexed repo
cdr stats                # Show statistics

# Database management
cdr config db neo4j      # Switch to Neo4j
cdr config db falkordb   # Switch to FalkorDB
cdr clean                # Clean orphaned nodes

# Analysis
cdr find name <name>     # Find by name
cdr analyze callers <fn> # Find callers
cdr analyze deps <mod>   # Analyze dependencies
```

## 💡 Pro Tips

1. **Use bundles for onboarding** - New team members get instant context
2. **Create bundles before major refactors** - Easy rollback if needed
3. **Share bundles instead of indexing instructions** - Consistent results
4. **Use version tags in bundle names** - Track what version you're analyzing
5. **Combine multiple bundles** - Load numpy, pandas, scikit-learn together

## 📖 Documentation

- **Full Guide:** `docs/BUNDLES.md`
- **Architecture:** `docs/BUNDLE_ARCHITECTURE.md`
- **Implementation:** `docs/BUNDLE_IMPLEMENTATION.md`
- **CLI Reference:** `CLI_Commands.md`

---

**Questions?** Open an issue on [GitHub](https://github.com/CodeGraphContext/CodeGraphContext/issues)
