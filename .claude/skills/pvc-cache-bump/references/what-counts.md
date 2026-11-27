# What the script counts as a reference

Read this when the user asks why the script stamped a reference or left it. The rules are those of `scripts/cache_bump.py` version 1.1.0.

## A reference

- The `href` or `src` in the opening tag of a `link` or `script` element, when its value ends in `.css`, `.js` or `.mjs`.
- The `href` of a `link` whose `rel` holds the word `icon`, for any file type. `shortcut icon` and `apple-touch-icon` count; `manifest` does not.
- Letter case does not matter. The value may be in double quotes, in single quotes or bare.
- The attribute name must be whole, so `data-src` is no reference.
- A value is not local when it starts with a scheme (`https:`, `data:`), with two slashes or with `#`. A backslash at the start counts as a slash. The script drops tabs and line breaks from the value before this test, as a browser does.
- An `img`, a `srcset` or an inline style is never a reference.

## Text that is never read as a tag

- Comments.
- The body of `script`, `style`, `textarea`, `title`, `xmp`, `iframe`, `noembed`, `noframes` and `plaintext`. A script body ends where a browser ends it, also when it holds `<!--` and a script tag. Inside `svg` or `math`, a slash before the `>` of such an element means no body, and a CDATA section runs to its `]]>`.
- The parts of `svg` and `math` that hold HTML follow the HTML rules: `foreignObject`, `desc` and `title` in `svg`, and `mi`, `mo`, `mn`, `ms`, `mtext` and an `annotation-xml` for HTML in `math`.
- Tags inside a `pre`, `code` or `listing` element that its own end tag closes. The script takes such an element for a code sample, though a browser loads a `link` or `script` tag in it. The element also ends at the end tag of a block that holds it, such as `p`, `li`, `td` or `div`, or at the end of the page. Then its tags count, since a browser closes it sooner.

## The query

- A reference with no query gets `?v=TOKEN`.
- In a query with a `v` parameter, only the `v` value changes. Every other parameter and the part after `#` stay.
- An `&`, a `;` or an ampersand written as a character reference, such as `&amp;` or `&#38;`, splits two parameters. The marks `?`, `#`, `=` and `;` count in that form too, such as `&quest;` or `&#63;`. The page keeps the form it uses.
- A bump changes no other byte of the URL. An empty query, such as `a.css?`, keeps its `?` and gets `v=TOKEN` after it. A `v` with no `=` keeps its name and gets `=TOKEN`.
- A query with no `v` parameter is a foreign query. It stays as it is, and the report lists it.
- A bare value gets its token without quotes, so an HTML validator may flag the `=` in it.

Six lines of a test page before (`<`) and after (`>`) a bump, as `diff` shows them:

```
8,13c8,13
< <link rel="stylesheet" href="css/fonts.css?family=Inter&v=1">
< <link rel="stylesheet" href="css/b.css?lang=en&amp;v=20261002#top">
< <link rel="stylesheet" href="css/c.css?v=20261002;lang=en">
< <link rel=stylesheet href=css/bare.css>
< <LINK REL="STYLESHEET" HREF="CSS/UPPER.CSS">
< <link rel='stylesheet' href='css/single.css'>
---
> <link rel="stylesheet" href="css/fonts.css?family=Inter&v=20261125">
> <link rel="stylesheet" href="css/b.css?lang=en&amp;v=20261125#top">
> <link rel="stylesheet" href="css/c.css?v=20261125;lang=en">
> <link rel=stylesheet href=css/bare.css?v=20261125>
> <LINK REL="STYLESHEET" HREF="CSS/UPPER.CSS?v=20261125">
> <link rel='stylesheet' href='css/single.css?v=20261125'>
```

## Pages and bytes

- Pages are the files that end in `.html` or `.htm`, in any letter case, under the root.
- The script reads and writes pages as bytes. Only the tokens change, so line ends, a UTF-8 byte order mark and all other bytes stay.
- The script writes a page to a temp file in its own folder, which then replaces the page. Right before the replace, it reads the page once more. When the page changed during the run, the script keeps it as it is and lists it as skipped. The mode bits stay, and on Windows the hidden and system bits stay too. The script does not write a page whose bytes stay the same.
