git pull
# DEFINE PATH
dir1=${PWD}

# START FRESH
rm -rf _site;

# BUILD WEBSITE (stop here if rendering fails, so a broken or partial _site is never pushed or synced)
if ! quarto render; then
    echo "quarto render failed: nothing was pushed or synced."; exit 1
fi
for f in _site/index.html _site/report/report.html; do
    if [ ! -s "$f" ]; then echo "$f is missing: nothing was pushed or synced."; exit 1; fi
done

# CLEAN UP 
cd _site; for i in $(find  ./ -name .DS_Store); do rm $i; done; cd "$dir1"
# remove empty duplicate folders such as "technical-details 2" that iCloud Desktop sync can create
find _site -depth -type d -empty -name '* [0-9]*' -exec rmdir {} \;

# SET CORRECT PERMISSIONS FOR ALL FILES 
for i in $(find _site -type f); do chmod 644 $i; done
for i in $(find _site -type d); do chmod 755 $i; done

# GITHUB SYNC
printf 'Would you like to push to GITHUB? (y/n)? '
read answer
if [ "$answer" != "${answer#[Yy]}" ] ;then 

    git config http.postBuffer 20242880000

    # PULL CLOUD REPO TO LOCAL
    git pull 

    # SYNC TO LOCAL REPO TO CLOUD 
    read -p 'ENTER MESSAGE: ' message
    echo "commit message = "$message; 
    git add ./; 
    # MAIN BRANCH
    git commit -m "$message"; 

    # PUSH NON-MAIN BRANCH
    #git push  -u origin w05-draft

    # PUSH MAIN BRANCH
    git push

else
    echo NOT PUSHING TO GTIHUB!
fi







# PUSH WEBSITE TO GU DOMAINS
# Target: https://seanhwang.georgetown.domains/dsan5000-project/
# --delete removes files in the target folder that are not in _site/, so the target is this project's own folder only.
printf 'Would you like to push to GU domains? (y/n)? '
read answer
if [ "$answer" != "${answer#[Yy]}" ] ;then 
    rsync -avz --delete _site/ lgupwdbqqiho@seanhwang.georgetown.domains:/home/lgupwdbqqiho/public_html/dsan5000-project/
else
    echo NOT PUSHING TO GU DOMAINS!
fi
