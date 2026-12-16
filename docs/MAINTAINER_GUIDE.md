# 👥 Maintainer Guide: Working with New Contributors

This guide helps maintainers effectively onboard and support new contributors to the LIBR project.

## 🎯 Quick Overview

We've made LIBR beginner-friendly with:
- **Simplified issue/PR templates** with emojis and clear language
- **Beginner Guide** with step-by-step instructions
- **Automated tools** for commit message validation
- **Setup script** for quick project setup
- **Clear project structure** (see the table in CONTRIBUTING.md)

## 📋 Maintainer Checklist for New Contributors

### When Someone Shows Interest:

1. **Welcome them warmly** - Remember, everyone was new once!
2. **Point them to resources**:
   - [Beginner Guide](BEGINNER_GUIDE.md)
   - `good first issue` labeled issues
   - Setup script: `./scripts/setup.sh`

3. **Suggest appropriate tasks** based on their background:
   - **Beginners**: Documentation, UI improvements, simple bug fixes
   - **Web developers**: `core/mod_client/frontend/` (React/TypeScript desktop UI)
   - **Mobile developers**: `mobile-app/` (Expo / React Native)
   - **Backend developers**: `core/libr/` (Go protocol core), `core/db/`, `services/`
   - **Ops / testing**: `testbed/`, `deploy/`

### When Reviewing First PRs:

1. **Be extra patient and helpful**
2. **Focus on encouragement** - praise what they did well
3. **Provide specific, actionable feedback**
4. **Link to relevant documentation** when requesting changes
5. **Explain the "why" behind your suggestions**

### Common New Contributor Issues & Solutions:

#### ❌ Wrong Commit Message Format
**Instead of:** "Please fix your commit message"
**Say:** "Great work! Let's fix the commit message format. Run `./scripts/validate-commit.sh \"feat: your description\"` to check the format. Here's what yours should look like: `feat: add login button`"

#### ❌ Missing Tests
**Instead of:** "Add tests"
**Say:** "This looks good! Could you add a simple test for this feature? Check the existing tests in the same directory for examples, or ask if you need help writing tests."

#### ❌ Not Following Project Structure
**Instead of:** "Wrong directory"
**Say:** "Thanks for the contribution! This code belongs in `core/mod_client/frontend/` since it's desktop UI code. Check the [project structure](../CONTRIBUTING.md#project-structure) for reference."

## Issues, pull requests and merging

**Issues.** Before labelling an issue `good first issue`, fill in every section of the
template, so nobody has to ask about scope or branch:

- **Problem / Goal**: what is wrong or missing, in a few sentences
- **Scope**: what changes, and what does not
- **Where**: files or functions to start from
- **Done when**: a checklist a reviewer can tick off
- **How to test**: commands or clicks, and the expected result

Assign the issue when someone asks for it.

**Pull requests.**

1. Contributor PRs target `staging`. If one targets `main`, change its base.
2. Approve the workflow run for first-time contributors, after reading the diff.
3. CI must be green. It does not run the release, desktop and changelog workflows, so test changes to those by hand.
4. Check every "Done when" item, then merge. `Fixes #N` closes the issue, because `staging` is the default branch.

**Releases.** Open a `staging` to `main` PR and merge it with a merge commit (not squash,
which makes the branches diverge), then tag as described in [RELEASE.md](RELEASE.md).

## 🏷️ Issue Labeling for Beginners

Use these labels to help newcomers find appropriate tasks:

- `good first issue` - Perfect for newcomers
- `documentation` - Writing/updating docs
- `help wanted` - Extra attention needed

## 🔧 Tools for Maintainers

### Quick Commands:
```bash
# Check if someone's commit message is correct
./scripts/validate-commit.sh "their commit message"

# Set up the project quickly
./scripts/setup.sh
```

### Template Responses for Common Situations:

#### **Welcoming a new contributor:**
```markdown
Hi @username! 👋 Welcome to LIBR! 

Thanks for your interest in contributing. If this is your first time contributing to open source, check out our [Beginner Guide](docs/BEGINNER_GUIDE.md) - it has everything you need to get started.

Feel free to ask questions if you get stuck. We're here to help! 🚀
```

#### **Assigning a first issue:**
```markdown
Great! I've assigned this issue to you. 

📚 **First time contributor?** Check out our [Beginner Guide](docs/BEGINNER_GUIDE.md)

🛠️ **Quick setup:** Run `./scripts/setup.sh` to set up the project

💬 **Need help?** Don't hesitate to comment here with questions!

Looking forward to your contribution! 🎉
```

#### **Reviewing a first PR:**
```markdown
Thanks for your first contribution to LIBR! 🎉 This is great work.

I have a few small suggestions:
1. [Specific, actionable feedback]
2. [Link to relevant docs if needed]

Don't worry - getting feedback is a normal part of the process. Every expert was once a beginner! 

💡 **Tip:** You can test your commit messages with `./scripts/validate-commit.sh "your message"`
```

## 📊 Success Metrics

Track these to measure beginner-friendliness:

- **First-time contributor retention** - Do they come back?
- **Time to first contribution** - How quickly can newcomers contribute?
- **Questions in issues** - Are people asking for help?
- **PR success rate** - How many first PRs get merged without major issues?

## 🆘 Escalation Process

When new contributors need extra help:

1. **First try** - Point to documentation and guides
2. **Second try** - Offer to pair program or have a call
3. **Third try** - Assign a mentor for one-on-one support

## 🚢 Releases and network operations

Cutting a release, deploying relays and DB nodes, and custody of community founder
keys are covered in [RELEASE.md](RELEASE.md).

## 📞 Contact Information

**Mentors for new contributors:**
- Aradhya Mahajan: +91 90581 38511
- Lakshya Jain: +91 79761 23107

Remember: **Our goal is not just to get contributions, but to grow confident, skilled developers who love open source!** 🌱
