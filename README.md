# cabbage-field

Your GitHub contributions as a field of cabbages, for your profile README. Busier days grow bigger cabbages. They roll away, then grow back.

<picture><source media="(prefers-reduced-motion: reduce)" srcset="docs/wide-still.webp"><source type="image/avif" srcset="docs/wide.avif"><img src="docs/wide.webp" alt="A greeting next to a grid of cabbages, one for each day with contributions" width="100%"></picture>

## Add it to your profile

1. In your profile repository (the one named after you), create `.github/workflows/cabbage-field.yml`:

   ```yaml
   name: Cabbage field
   on:
     schedule:
       - cron: "17 3 * * *"
     workflow_dispatch:
   permissions:
     contents: write
   jobs:
     draw:
       runs-on: ubuntu-latest
       steps:
         - uses: Canta360/cabbage-field@v1
           with:
             title: Hi, I'm Your Name.
             text: |
               One line about you.
               And another one.
         - name: Publish to the cabbage-field branch
           env:
             GH_TOKEN: ${{ github.token }}
           run: |
             cd cabbage-field
             git init -q -b cabbage-field
             git add .
             git -c user.name="github-actions[bot]" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" commit -qm "Update the cabbage field"
             gh auth setup-git
             git push -f "https://github.com/$GITHUB_REPOSITORY.git" cabbage-field
   ```

2. On the Actions tab, open **Cabbage field** and choose **Run workflow**.
3. Add this to your README, with your name in place of both `YOU`s in each address:

   ```html
   <picture>
     <source media="(max-width: 767px) and (prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/YOU/YOU/cabbage-field/narrow-still.webp">
     <source type="image/avif" media="(max-width: 767px)" srcset="https://raw.githubusercontent.com/YOU/YOU/cabbage-field/narrow.avif">
     <source media="(max-width: 767px)" srcset="https://raw.githubusercontent.com/YOU/YOU/cabbage-field/narrow.webp">
     <source media="(prefers-reduced-motion: reduce)" srcset="https://raw.githubusercontent.com/YOU/YOU/cabbage-field/wide-still.webp">
     <source type="image/avif" srcset="https://raw.githubusercontent.com/YOU/YOU/cabbage-field/wide.avif">
     <img src="https://raw.githubusercontent.com/YOU/YOU/cabbage-field/wide.webp" alt="Hi, I'm Your Name." width="100%">
   </picture>
   ```

Browsers that support AVIF get a file less than half the size; the rest get WebP. The field is redrawn once a day. The `cabbage-field` branch holds only the images and is replaced each time, so your repository does not grow and your main branch is left alone.

## Options

| Input | Default | |
|---|---|---|
| `user` | the repository owner | Whose contributions to draw |
| `title` | `Hi, I'm USER.` | The large text. Shrinks to fit |
| `text` | none | Up to two lines under the title |
| `weeks` | `15` | How many weeks to show, from 4 to 15 |
| `out` | `cabbage-field` | Folder to write the images to |
| `token` | the workflow's token | Used to read the contributions |

Cabbage sizes follow the same four levels as the contribution graph on your profile.

## Run it yourself

Needs Python 3.10 or later.

```sh
pip install -r requirements.txt
python cabbage_field.py --demo --title "Hi, I'm Your Name."
```

`--demo` uses made-up data. For real contributions, set `GITHUB_TOKEN` and use `--user NAME` instead. Colors, sizes and speeds are at the top of `cabbage_field.py`.

## License

[Apache License 2.0](LICENSE), except for the font in `assets`, which is under the [SIL Open Font License 1.1](assets/MPLUS1-OFL.txt). The cabbages are rendered from a [CC0 3D model](https://sketchfab.com/3d-models/cc0-cabbage-b-oleracea-var-capitata-5e15ee8fb8ed4aedaf73f9628f3f83a7) by ffish.asia / floraZia.com. See [NOTICE](NOTICE).
