# AI 短剧生成工具

**你写剧，它交成片。**

给智能体和终端用的 AI 短剧生成工具。整部剧写在一个文件里：每一集先看剧本，你同意了才拍，拿到的是剪好的竖屏成片，镜头、配音、配乐都在里面，每一集都是同一批人物。

一集 60 秒的 AI 短剧，720p $18，1080p $27，以上全部包含。90 秒的，$27 或 $40.50。

[申请密钥](https://loopling.ai/developers/keys?lang=zh) · [用 loopling 拍的片子](https://loopling.ai/community) · [影片接口文档](https://loopling.ai/developers/docs/films?lang=zh) · [English](README.md)

## 拍一集

密钥需要先充值一次，10 美元起。写剧本不收钱。

```bash
export LOOPLING_API_KEY="lpl_…"
```

### 交给你的智能体

把这个 skill 装进 Claude Code、Codex、Cursor 或任何支持 skill 的智能体，然后说：「拍我这部剧的第一集。」它会先给你看剧本，你没点头就不会开拍。

```bash
npx skills add loopling-ai/ai-short-drama-maker
```

### 自己动手

需要 Python 3.9 或更新的版本，不用装别的。

```bash
git clone https://github.com/loopling-ai/ai-short-drama-maker
cd ai-short-drama-maker
```

写第一集的剧本，给你看：

```bash
python3 drama.py script 1
```

开拍，成片存为 `series/01.mp4`：

```bash
python3 drama.py film 1
```

接着第一集写第二集，人物不变：

```bash
python3 drama.py script 2
```

## 整部剧写在一个文件里

`series.json` 就是整部剧。仓库里这份是示例，换成你自己的：

```json
{
  "title": "替身",
  "about": "竖屏短剧，中文对白。一家小剧场，一个晚上。每集停在一句没有回答的话上。",
  "seconds": 60,
  "aspect_ratio": "9:16",
  "people": [
    { "name": "林夏", "who": "26 岁，替补演员。黑色短发，灰色排练毛衣。" },
    { "name": "沈曼", "who": "38 岁，女主角。红棕长发，米白丝绸衬衫。", "from": 3 }
  ],
  "episodes": [
    "离开场还有十分钟，沈曼的化妆间是空的。林夏发现椅背上的红大衣，口袋里有一张纸条。",
    "林夏一字不差演完全场，到最后一句停住了。第六排一个男人站起来，替她说了出来。"
  ]
}
```

- **`episodes`**：每一集的完整剧本，连对白一起放进来；也可以用自己的话写这一集发生了什么。
- **`people`**：名字，和他是谁。想用指定的脸，加上 `photo`，可以是和 `series.json` 放在一起的图片，也可以是 `https://` 地址。`from` 是这个人第几集出场。
- **`about`**：世界观、画风、语言，每一集都不变的东西。
- **`seconds`**：每集 15 到 900 秒。某一集要单独定长度，这样写：`{ "story": "…", "seconds": 90 }`。
- **`resolution`**：不写就是 `1080p`。写 `720p`，便宜三分之一。

## 先看剧本

`python3 drama.py script 1` 把每个镜头、每句台词都列出来，看完再决定拍不拍。想改就直接说，重写不收钱：

```bash
python3 drama.py change 1 "先让她看到纸条，再看到大衣"
```

开拍用的就是你看过的那一版。中间剧本变过，就不会开拍。

## AI 短剧一集多少钱

成片每秒 0.30 美元（720p）或 0.45 美元（1080p），剧本、镜头、配音、配乐、剪辑都在内。

| 一集 | 价格 | 10 集 | 30 集 | 60 集 |
| --- | ---: | ---: | ---: | ---: |
| 60 秒，720p | $18 | $180 | $540 | $1,080 |
| 60 秒，1080p | $27 | $270 | $810 | $1,620 |
| 90 秒，720p | $27 | $270 | $810 | $1,620 |
| 90 秒，1080p | $40.50 | $405 | $1,215 | $2,430 |
| 2 分钟，720p | $36 | $360 | $1,080 | $2,160 |
| 2 分钟，1080p | $54 | $540 | $1,620 | $3,240 |
| 3 分钟，720p | $54 | $540 | $1,620 | $3,240 |
| 3 分钟，1080p | $81 | $810 | $2,430 | $4,860 |

不拍的剧本不收钱，没拍成的也不收钱。`python3 drama.py cost` 会算出你整部剧的价格。整季怎么算（英文）：[AI short drama cost per episode](https://loopling.ai/guides/ai-short-drama-cost)。

## 常见问题

### 有没有 API 能把剧本拍成短剧？

有。把剧本发给 [`POST /v1/films`](https://loopling.ai/developers/docs/films?lang=zh)，拿到的是一整集成片：镜头、配音、配乐和剪辑都在一个文件里。60 秒一集，720p 是 $18，1080p 是 $27。

### 怎么让每一集的人物都一样？

每一集都接着上一集拍。上一集的人物、场景、画风、声音和成片会一起交给下一集，照着来。在接口里就是一个字段：[`continues`](https://loopling.ai/developers/docs/films?lang=zh#sec-continues)。不写代码也能拍（英文）：[AI short drama maker](https://loopling.ai/guides/ai-short-drama-maker)。

### 能用我自己的剧本吗？

能。把整集剧本连对白一起放进去就行，一集的全部文字最多 64,000 个字符。

### 拍完还能改吗？

能。剪辑、字幕、配乐、配音，改多少次都不收钱。重拍的镜头按秒计价，先报价再拍。[怎么改](https://loopling.ai/developers/docs/films?lang=zh#sec-changes)。

### 一集能多长？能做横屏吗？

15 秒到 15 分钟，720p 或 1080p。默认竖屏 `9:16`，也可以是 `16:9`、`4:3`、`3:4`、`1:1`；`21:9` 只有 1080p。

### 能单独拿到每个镜头吗？

能，5 分钟以内的每一集都可以：每个镜头一个 MP4，拿去自己剪。[下载每个镜头](https://loopling.ai/developers/docs/films?lang=zh#sec-footage)。

### 命令中途断了怎么办？

再运行一遍同样的命令。它从断的地方接着来，不会重复拍，也不会重复收钱。

## 只拍一部片，或者只要单个镜头

一段文字拍一部片：[ai-film-generator-api](https://github.com/loopling-ai/ai-film-generator-api)。单个视频按秒计费，用同一把密钥：[seedance-api](https://github.com/loopling-ai/seedance-api)。

MIT 许可。
