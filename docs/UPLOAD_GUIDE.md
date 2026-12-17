# Upload your portfolio repository

Nothing has been pushed. Before publishing, confirm academic and dataset/model rights (see data/README.md).

Recommended repository name: `ai-personalized-task-manager`

Description: AI-assisted task planning with ensemble duration prediction, priority classification and wellbeing-aware scheduling, built in Python and Streamlit.

Topics: python, machine-learning, streamlit, sqlite, task-scheduling, productivity, scikit-learn, graduation-project.

## Simplest route: laptop with GitHub Desktop (no ChatGPT required)
1. Download the prepared ZIP on the iPad. Transfer it to the laptop via a private cloud drive, AirDrop (Mac), USB or another trusted file transfer.
2. Extract the ZIP. Keep the directory structure; do not upload the ZIP itself as your repository.
3. In GitHub Desktop, clone your existing GitHub repository. Copy all contents of the extracted project directory (including .gitignore and folders) into the clone, replacing the default README and .gitignore if present.
4. Review the changes, confirm no original database or data files slipped in, commit with a message such as "Publish graduation project", and push when ready.

## iPad only: GitHub in Safari
GitHub's web upload supports up to 100 files per batch, each no larger than 25 MiB. The packaged files fit that limit.
Extract using Files, then open the repository in Safari (desktop website if needed). Upload root files using Add file > Upload files; preserve subfolders. If the iPad file picker cannot select directories, create folders using Add file > Create new file with a path such as `models/README.md`, then navigate into each folder and upload its contents individually. Use the actual README files when available; otherwise remove placeholder files afterward. Repeat for nested `docs/figures/`. Use GitHub Desktop or Git if this is cumbersome.
For `.gitignore`, use the existing GitHub Python ignore file or create/edit it directly if the iPad Files picker hides dotfiles. Copy the complete packaged .gitignore rules to it.
Ensure both `models/duration_model.pkl.xz.part00` and `models/duration_model.pkl.xz.part01` are uploaded with exact names.

GitHub docs: https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository
