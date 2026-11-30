# 🚀 Quick Reference - Bundle Registry Commands

## 📋 **CLI Commands Cheat Sheet**

### **List Available Bundles**
```bash
cdr registry list                    # Show all bundles
cdr registry list --verbose          # Show with download URLs
cdr registry list -v                 # Short form
```

### **Search for Bundles**
```bash
cdr registry search flask            # Search by name
cdr registry search http             # Search by keyword
cdr registry search "web framework"  # Search phrase
```

### **Download Bundles**
```bash
cdr registry download flask          # Download to current dir
cdr registry download flask -o ./bundles  # Download to specific dir
cdr registry download flask --load   # Download and auto-load
cdr registry download flask -l       # Short form
```

### **Load Bundles (Auto-Download)**
```bash
cdr load flask                       # Auto-downloads if needed
cdr load httpx --clear               # Clear DB before loading
cdr load /path/to/bundle.cgc         # Load from local file
```

### **Request Custom Bundle**
```bash
cdr registry request https://github.com/encode/httpx
cdr registry request https://github.com/pallets/flask
```

---

## 🌐 **Website Features**

### **Browse Bundles**
- Visit: https://codegraphcontext.vercel.app
- Scroll to: "Pre-indexed Repositories"
- Features: Search, filter, download

### **Generate Custom Bundle**
- Scroll to: "Generate Custom Bundle"
- Enter: GitHub repository URL
- Click: "Generate Bundle"
- Wait: 5-10 minutes
- Download: When ready

---

## 📊 **Common Workflows**

### **Quick Start: Load a Bundle**
```bash
# One command - downloads and loads
cdr load flask
```

### **Browse Before Downloading**
```bash
# See what's available
cdr registry list

# Search for something specific
cdr registry search web

# Download and load
cdr load fastapi
```

### **Generate Custom Bundle**
```bash
# Request generation
cdr registry request https://github.com/psf/requests

# Wait 5-10 minutes, then:
cdr load requests
```

---

## 🔍 **Explore Loaded Bundles**

### **View Repository Info**
```bash
cdr list                             # List all loaded repos
cdr stats                            # Show database stats
cdr stats /path/to/repo              # Stats for specific repo
```

### **Query the Graph**
```bash
# Find all classes
cdr query "MATCH (c:Class) RETURN c.name LIMIT 20"

# Find all functions
cdr query "MATCH (f:Function) RETURN f.name LIMIT 20"

# Search for specific code
cdr find name Flask
cdr find name render_template
```

---

## 📦 **Available Bundles**

Current bundles in registry:
- **flask** - Lightweight web framework (316K)
- **httpx** - HTTP client (268K)
- **fastapi** - Modern API framework (796K)
- **requests** - HTTP library (224K)
- **StatWrap** - Statistics wrapper (380K)

*Use `cdr registry list` for latest*

---

## 🆘 **Help Commands**

```bash
cdr --help                           # General help
cdr registry --help                  # Registry commands help
cdr registry list --help             # Specific command help
cdr registry download --help
cdr registry search --help
cdr registry request --help
```

---

## 🎯 **Examples**

### **Example 1: Quick Load**
```bash
$ cdr load flask
Bundle 'flask' not found locally.
Attempting to download from registry...
✓ Downloaded successfully: flask-main-2579ce9.cgc
✅ Successfully imported flask-main-2579ce9.cgc
   Nodes: 4,534 | Edges: 9,218
```

### **Example 2: Search and Download**
```bash
$ cdr registry search http
Found 1 matching bundle(s)
┃ httpx │ encode/httpx │ main │ 268K ┃

$ cdr load httpx
✓ Downloaded and loaded successfully!
```

### **Example 3: Browse All**
```bash
$ cdr registry list
Available Bundles
┃ flask    │ pallets/flask   │ 316K ┃
┃ httpx    │ encode/httpx    │ 268K ┃
┃ fastapi  │ fastapi/fastapi │ 796K ┃
┃ requests │ psf/requests    │ 224K ┃
```

---

## 💡 **Tips**

1. **Auto-Download:** `cdr load` automatically downloads from registry if not found locally
2. **Search First:** Use `cdr registry search` to find bundles before downloading
3. **Verbose Mode:** Add `-v` to see download URLs
4. **Clear Database:** Use `--clear` flag to replace existing data
5. **Local Files:** `cdr load` works with both bundle names and file paths

---

## 🔗 **Resources**

- **Documentation:** `/docs/ON_DEMAND_BUNDLES.md`
- **CLI Guide:** `/CLI_REGISTRY_COMMANDS.md`
- **Website:** https://codegraphcontext.vercel.app
- **GitHub:** https://github.com/CodeGraphContext/CodeGraphContext

---

## ✅ **Quick Checklist**

- [ ] List available bundles: `cdr registry list`
- [ ] Search for a bundle: `cdr registry search <query>`
- [ ] Download a bundle: `cdr load <name>`
- [ ] View loaded repos: `cdr list`
- [ ] Query the graph: `cdr query "<query>"`

---

**Save this file for quick reference!** 📌

All commands are ready to use. Just run them in your terminal! 🚀
