# Privacy policy: The Sector Table Autopost

Last updated: December 15, 2026

The Sector Table Autopost is a script that publishes The Sector Table's own stock-chart
images and videos to The Sector Table's own accounts (YouTube, Instagram, Facebook and
other social networks).

## What the app accesses
- Only the accounts of The Sector Table, with the permission to upload posts and videos.
- It does not read, collect or store data about viewers or other users.

## What the app stores
- The access keys for The Sector Table's own accounts, kept as encrypted GitHub Secrets.
- A list of posts already published, so that nothing is posted twice.

## YouTube API Services
- The app uses YouTube API Services to upload The Sector Table's own videos.
- By using the app, the account owner agrees to the
  [YouTube Terms of Service](https://www.youtube.com/t/terms).
- Google's handling of data is described in the
  [Google Privacy Policy](https://policies.google.com/privacy).
- The app uses only the `youtube.upload` permission. It does not read, collect or store
  any YouTube API data (no channel data, video lists, comments or statistics).
- The app does not use cookies and does not track anyone.

## Sharing
The app shares no data with anyone.

## Deleting data and revoking access
- The account owner can remove the app's access at any time at
  https://myaccount.google.com/permissions or through the
  [Google security settings page](https://myaccount.google.com/connections).
- To delete the stored access key, the owner deletes the secrets `YT_CLIENT_ID`,
  `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN` in GitHub. The app then has no access.
- The app stores no YouTube API data, so there is no other data to delete. A request
  to delete data can also be made by opening an issue (see Contact); it is handled
  within 7 days.

## Contact
Open an issue at https://github.com/xshadow8bits/the-sector-table/issues.
