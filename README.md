# Subrata Kumar Debata — Portfolio and Blog

A responsive portfolio and Markdown-powered blog for Subrata Kumar Debata. GitHub Pages builds the blog with Jekyll.

## Write a blog post

Create a Markdown file in `_posts/` named with its publish date and URL slug:

```text
_posts/YYYY-MM-DD-your-post-title.md
```

Start the file with front matter:

```yaml
---
layout: post
title: "Your post title"
date: 2026-12-10 09:00:00 +0530
description: "A short summary for the blog index and search results."
---
```

Use the real publication date in the `date` field. Write the article below the closing `---` using Markdown. Commit and push the post to `main`; GitHub Pages will build and publish it under `/blog/your-post-title/`. Posts appear automatically on `/blog/` and in `/feed.xml`.

## Local preview

The portfolio can still be previewed as static files with:

```powershell
python -m http.server 4173
```

For a rendered Jekyll preview, install Ruby and Bundler, then run:

```powershell
bundle install
bundle exec jekyll serve
```

Visit `http://localhost:4000`.

## Deploy

GitHub Pages builds and deploys the site from the repository's `main` branch.

For automatic Vercel deployments, connect this GitHub repository in the Vercel
project's **Settings → Git** page. The build settings are defined in
[`vercel.json`](./vercel.json); pushes to `main` deploy to production, and other
branches receive preview deployments. Vercel installs gems with `bundle install`,
builds the site with Jekyll, and publishes the generated `_site` directory.

After deployment, add the live URL to the Portfolio section in the
[GitHub profile README](https://github.com/subratadebata/subratadebata).

## Likes and comments

Blog posts use Giscus, backed by the repository's GitHub Discussions. Readers
sign in with GitHub to react or comment; discussions are public. The same post
path shares one discussion on GitHub Pages and Vercel.

Each post also has a share button. It opens the device's share options when
available, or copies the article link to the clipboard.
