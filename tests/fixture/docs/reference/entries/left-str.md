# LEFT$

`LEFT$` gives the first characters of a string, in this fixture.

## Syntax

<!-- begin generated: syntax -->
```text
LEFT$(text$, count%)
```

From a made-up table.
<!-- end generated -->

## Arguments

- `text$`: a string.
- `count%`: how many characters.

## Result

A `STRING`.

## Behavior

A count of 0 gives `""`.
<!-- src: verification\v1_strings -->

A negative count gives `""` too. See [the behavior of RIGHT$](right-str.md#behavior).
<!-- src: verification\v1_strings; D-001 -->

- An item of a list, with a source of its own.
  <!-- src: language/strings "Left" -->

| Count | Result |
|---|---|
| 0 | `""` |
<!-- src: read: tools\thing\README.md:1-2 -->

## Errors

None, in this fixture.
<!-- src: no\such\file; Q-001 -->

## Availability

<!-- begin generated: availability -->
Supported. All 2 programs that use it compile.
<!-- end generated -->

## Example

<!-- begin generated: example:left-str_1 -->
```qb64
' A comment with PRINT in it
REM another comment
a$ = "PRINT FOR sale"
PRINT LEFT$(a$, 5); &HFF; 1.5E3
LINE INPUT "Name"; n$
FOR i = 1 TO 2: PRINT i: NEXT
'$INCLUDE: 'x.bi'
$INCLUDE: 'y.bi'
```

Output:

```text
PRINT
```
<!-- end generated -->

## See also

[`RIGHT$`](right-str.md), [the chapter on strings](../chapters/strings.md).
