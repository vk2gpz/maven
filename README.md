# vk2gpz Maven repository

Public Maven repository served by GitHub Pages at **https://repo.vk2gpz.com**.

| Path | Contents |
|---|---|
| `releases/` | Release versions |
| `snapshots/` | `-SNAPSHOT` versions |
| `javadoc/` | Javadoc of every published version: [repo.vk2gpz.com/javadoc](https://repo.vk2gpz.com/javadoc/) |

## Packages

All packages are in the group `com.vk2gpz`. The **latest** javadoc link always opens the newest release.

<!-- packages:start -->
<!-- packages:end -->

## Using it

```kotlin
repositories {
    maven { url = uri("https://repo.vk2gpz.com/releases") }
    maven { url = uri("https://repo.vk2gpz.com/snapshots") } // only if you need snapshots
}
dependencies {
    implementation("com.vk2gpz:elmer-core:1.1.1")
}
```

Maven:

```xml
<repository>
  <id>vk2gpz</id>
  <url>https://repo.vk2gpz.com/releases</url>
</repository>
```

## Publishing to it

Libraries publish into a local clone of this repo (`~/Code/maven`), which is then committed and pushed. In elmer and elmer-mc, `./gradlew publishPublic` does all of this.
Sources jars are never published here.

After every push, GitHub Actions ([update-site.yml](.github/workflows/update-site.yml)) runs [`tools/update_site.py`](tools/update_site.py) and commits the result:
- it unpacks the javadoc jars into `javadoc/`;
- it updates the package table above and on the [front page](https://repo.vk2gpz.com).

To run it by hand: `python3 tools/update_site.py`.

Private artifacts are not published here; they go to GitHub Packages on their own (private) repos.
