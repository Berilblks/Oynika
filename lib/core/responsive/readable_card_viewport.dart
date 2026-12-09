import 'package:flutter/material.dart';

class ReadableCardViewport extends StatefulWidget {
  const ReadableCardViewport({super.key, required this.child});
  final Widget child;
  @override
  State<ReadableCardViewport> createState() => _ReadableCardViewportState();
}

class _ReadableCardViewportState extends State<ReadableCardViewport> {
  final _scroll = ScrollController();
  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scrollbar(
    controller: _scroll,
    thumbVisibility: true,
    child: SingleChildScrollView(
      controller: _scroll,
      primary: false,
      child: widget.child,
    ),
  );
}
